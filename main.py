import streamlit as st
import os
import pandas as pd
import yfinance as yf
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langchain_community.utilities.tavily_search import TavilySearchAPIWrapper
from langgraph.graph import StateGraph, END
from typing import TypedDict, List, Annotated
import operator
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
from sklearn.linear_model import LinearRegression
import numpy as np
from datetime import datetime, timedelta
from dotenv import load_dotenv

# --- 1. API 키 설정 ---
# .env 파일에서 환경변수 로드
load_dotenv()

# .env 파일에서 API 키를 가져오되, 없으면 사이드바에서 입력받기
if not os.getenv("OPENAI_API_KEY") or not os.getenv("TAVILY_API_KEY"):
    st.warning(".env 파일에 API 키가 설정되지 않았습니다. 사이드바에서 입력해주세요.")
    # 사이드바에 API 키 입력 필드 추가 (.env에 없을 경우)
    with st.sidebar:
        st.header("API 키 설정")
        openai_key = st.text_input("OpenAI API Key", type="password", value=os.getenv("OPENAI_API_KEY", ""))
        tavily_key = st.text_input("Tavily API Key", type="password", value=os.getenv("TAVILY_API_KEY", ""))
        if openai_key:
            os.environ["OPENAI_API_KEY"] = openai_key
        if tavily_key:
            os.environ["TAVILY_API_KEY"] = tavily_key


# Matplotlib 한글 폰트 설정
@st.cache_resource
def load_font():
    try:
        # NanumGothic.ttf 폰트가 시스템에 설치되어 있다고 가정
        font_path = fm.findSystemFonts(fontpaths=None, fontext='ttf')
        nanum_gothic = [f for f in font_path if 'NanumGothic' in f]
        if nanum_gothic:
            fm.fontManager.addfont(nanum_gothic[0])
            plt.rc('font', family='NanumGothic')
        else: # 나눔고딕이 없을 경우 기본 폰트 사용
            pass
    except Exception as e:
        print(f"폰트 로딩 중 오류: {e}")
        pass # 폰트 로딩 실패시에도 앱은 계속 실행되도록 함
load_font()


# --- 2. 에이전트가 사용할 도구(Tools) 정의 ---

@tool
def get_stock_financials(ticker: str):
    """
    주어진 주식 티커(ticker)에 대한 주요 재무 정보를 조회합니다. 
    P/E 비율, PER, 배당 수익률 등의 정보를 포함합니다.
    """
    try:
        stock = yf.Ticker(ticker)
        info = stock.info
        
        financials = {
            "기업명": info.get("shortName", "N/A"),
            "업종": info.get("sector", "N/A"),
            "시가총액(백만)": info.get("marketCap", 0) / 1000000,
            "주가수익비율(PER)": info.get("trailingPE", "N/A"),
            "주가순자산비율(PBR)": info.get("priceToBook", "N/A"),
            "배당수익률(%)": info.get("dividendYield", 0) * 100,
            "52주 최고가": info.get("fiftyTwoWeekHigh", "N/A"),
            "52주 최저가": info.get("fiftyTwoWeekLow", "N/A"),
            "기관 투자자 비율(%)": info.get("heldPercentInstitutions", 0) * 100,
        }
        return {k: (f"{v:.2f}" if isinstance(v, (int, float)) else v) for k, v in financials.items()}
    except Exception as e:
        return f"재무 정보 조회 중 오류 발생: {e}"

@tool
def search_stock_news_and_social_media(company_name: str):
    """
    주어진 회사 이름과 관련된 최신 뉴스 및 소셜 미디어(트위터) 동향을 검색합니다.
    """
    try:
        search = TavilySearchAPIWrapper()
        query = f'"{company_name}" 주식 관련 최신 뉴스 및 트위터 반응'
        results = search.results(query, max_results=10)
        return [res['content'] for res in results]
    except Exception as e:
        return f"뉴스 및 소셜 미디어 검색 중 오류 발생: {e}"

@tool
def plot_stock_price_and_prediction(ticker: str):
    """
    과거 1년간의 주가 데이터를 가져와 그래프를 그리고, 간단한 선형 회귀 모델로 향후 30일간의 주가를 예측하여 함께 표시합니다.
    그래프는 파일로 저장되고, 파일 경로를 반환합니다.
    """
    try:
        end_date = datetime.now()
        start_date = end_date - timedelta(days=365)
        
        data = yf.download(ticker, start=start_date, end=end_date)
        if data.empty:
            return "주가 데이터를 가져올 수 없습니다. 티커를 확인해주세요."

        data['Date'] = data.index
        data['Days'] = (data['Date'] - data['Date'].min()).dt.days

        X = data[['Days']]
        y = data['Close']
        
        model = LinearRegression()
        model.fit(X, y)
        
        future_days = np.arange(X['Days'].max() + 1, X['Days'].max() + 31).reshape(-1, 1)
        future_pred = model.predict(future_days)
        
        future_dates = [data.index.max() + timedelta(days=i) for i in range(1, 31)]

        plt.figure(figsize=(10, 6))
        plt.plot(data.index, data['Close'], label='실제 종가')
        plt.plot(future_dates, future_pred, label='향후 30일 예측', linestyle='--')
        plt.title(f'{ticker} 지난 1년간 주가 및 30일 예측')
        plt.xlabel('날짜')
        plt.ylabel('종가')
        plt.legend()
        plt.grid(True)
        
        # 그래프 파일 저장
        if not os.path.exists("charts"):
            os.makedirs("charts")
        
        filename = f"charts/stock_chart_{ticker}_{datetime.now().strftime('%Y%m%d%H%M%S')}.png"
        plt.savefig(filename)
        plt.close()
        
        return filename
    except Exception as e:
        return f"그래프 생성 중 오류 발생: {e}"


# --- 3. 에이전트 상태(State) 및 역할(Node) 정의 ---

class AgentState(TypedDict):
    ticker: str
    company_name: str
    financial_analysis: str
    news_analysis: str
    chart_path: str
    final_report: str

# 각 에이전트(노드)가 수행할 작업을 함수로 정의
def financial_analyst(state: AgentState):
    """재무 분석가: 재무 데이터를 가져와 분석하고 요약합니다."""
    st.write("📈 재무 분석가 작업 시작...")
    ticker = state['ticker']
    financial_data = get_stock_financials(ticker)
    company_name = financial_data.get('기업명', ticker)

    llm = ChatOpenAI(model="gpt-5", temperature=0.7)
    prompt = f"""
    당신은 전문 재무 분석가입니다. 다음 재무 데이터를 바탕으로 주식 초보 투자자가 이해하기 쉽게 핵심 지표를 설명하고, 기업의 재무 상태에 대한 간략한 분석을 제공해주세요.
    긍정적인 부분과 우려되는 부분을 균형있게 언급해주세요.

    [재무 데이터]
    {financial_data}

    분석 결과:
    """
    response = llm.invoke(prompt)
    st.write("📈 재무 분석 완료.")
    return {"company_name": company_name, "financial_analysis": response.content}

def news_analyst(state: AgentState):
    """뉴스 분석가: 최신 뉴스와 소셜 미디어 동향을 검색하고 종합합니다."""
    st.write("📰 뉴스 분석가 작업 시작...")
    company_name = state['company_name']
    news_data = search_stock_news_and_social_media(company_name)
    
    llm = ChatOpenAI(model="gpt-4o", temperature=0)
    prompt = f"""
    당신은 시장 분석가입니다. 다음은 '{company_name}'에 대한 최신 뉴스 및 소셜 미디어 데이터입니다.
    이 정보를 바탕으로 시장의 전반적인 분위기(긍정적, 부정적, 중립적)를 파악하고, 주가에 영향을 미칠 만한 주요 이슈들을 요약해주세요.
    초보 투자자가 이해하기 쉽게 설명해야 합니다.

    [뉴스 및 소셜 데이터]
    {news_data}

    분석 및 요약:
    """
    response = llm.invoke(prompt)
    st.write("📰 뉴스 분석 완료.")
    return {"news_analysis": response.content}

def technical_analyst(state: AgentState):
    """기술 분석가: 주가 차트를 생성합니다."""
    st.write("📊 기술 분석가 작업 시작...")
    ticker = state['ticker']
    chart_result = plot_stock_price_and_prediction(ticker)
    st.write("📊 차트 생성 완료.")
    return {"chart_path": chart_result}


def report_writer(state: AgentState):
    """보고서 작성가: 모든 분석 결과를 취합하여 최종 보고서를 작성합니다."""
    st.write("✍️ 최종 보고서 작성 시작...")
    
    llm = ChatOpenAI(model="gpt-4o", temperature=0.2)
    prompt = f"""
    당신은 최고의 투자 자문가입니다. 당신의 고객은 주식 초보 투자자이며, 감정적인 투자를 지양하고 데이터 기반의 투자 습관을 기르고 싶어합니다.
    아래의 분석 자료들을 바탕으로 '{state['company_name']}({state['ticker']})'에 대한 최종 투자 분석 보고서를 작성해주세요.

    보고서는 다음 구조를 따라야 합니다:
    1.  **기업 개요**: 어떤 회사인지 간략히 소개.
    2.  **재무 분석**: 재무 분석가의 요약을 바탕으로, 초보자가 이해하기 쉽게 핵심 내용을 설명.
    3.  **시장 동향 분석**: 뉴스 및 소셜 미디어 분석가의 요약을 바탕으로, 현재 시장의 분위기와 주요 이슈를 설명.
    4.  **종합 투자 의견**: 모든 정보를 종합하여, '매수', '매도', '중립(관망)' 중 하나의 의견을 제시. 왜 그렇게 생각하는지에 대한 명확하고 논리적인 근거를 3~4문장으로 제시해야 합니다. 특히, 초보 투자자를 위해 잠재적 리스크와 기회 요인을 함께 언급해주세요.

    **[재무 분석 결과]**
    {state['financial_analysis']}

    **[시장 동향 분석 결과]**
    {state['news_analysis']}
    
    ---
    
    위 내용을 바탕으로 마크다운 형식의 최종 보고서를 작성하세요.
    """
    response = llm.invoke(prompt)
    st.write("✍️ 보고서 작성 완료!")
    return {"final_report": response.content}


# --- 4. LangGraph 워크플로우(Graph) 구축 ---

workflow = StateGraph(AgentState)

# 노드(에이전트) 추가
workflow.add_node("financial_analyst", financial_analyst)
workflow.add_node("news_analyst", news_analyst)
workflow.add_node("technical_analyst", technical_analyst)
workflow.add_node("report_writer", report_writer)

# 엣지(작업 흐름) 연결
workflow.set_entry_point("financial_analyst")
workflow.add_edge("financial_analyst", "news_analyst")
workflow.add_edge("news_analyst", "technical_analyst")
workflow.add_edge("technical_analyst", "report_writer")
workflow.add_edge("report_writer", END)

# 그래프 컴파일
app = workflow.compile()


# --- 5. Streamlit UI 구성 ---

st.set_page_config(page_title="AI 주식 분석 보고서 에이전트", layout="wide")
st.title("🤖 AI 주식 분석 보고서 에이전트")
st.markdown("""
이 에이전트는 주식 초보 투자자를 위해 만들어졌습니다. 
분석하고 싶은 종목의 **티커(Ticker)**를 입력하세요. (예: AAPL, GOOGL, 005930.KS)
그러면 재무, 뉴스, 소셜 미디어 데이터를 종합 분석하여 데이터 기반의 투자 보고서를 생성해 드립니다.
""")

ticker_input = st.text_input("분석할 주식 티커를 입력하세요:", placeholder="예: MSFT (마이크로소프트)")

if st.button("분석 시작!"):
    if not os.environ.get("OPENAI_API_KEY") or not os.environ.get("TAVILY_API_KEY"):
        st.error("API 키를 먼저 설정해주세요.")
    elif not ticker_input:
        st.warning("분석할 주식 티커를 입력해주세요.")
    else:
        with st.spinner("멀티에이전트가 보고서를 작성 중입니다... 잠시만 기다려주세요."):
            try:
                inputs = {"ticker": ticker_input}
                final_state = app.invoke(inputs)
                
                st.subheader(f"'{final_state['company_name']}' 분석 보고서")
                st.markdown(final_state['final_report'])
                
                st.subheader("주가 분석 및 예측 그래프")
                chart_path = final_state.get('chart_path', '')
                if chart_path and not chart_path.startswith("그래프 생성 중 오류") and os.path.exists(chart_path):
                    st.image(chart_path, caption=f"{final_state['company_name']} 주가 차트 및 예측")
                else:
                    st.warning(f"차트를 생성하지 못했습니다. 메시지: {chart_path}")
            except Exception as e:
                st.error(f"분석 중 오류가 발생했습니다: {e}")