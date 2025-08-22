# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a Korean stock analysis agent built with Python using Streamlit as the frontend and LangGraph for multi-agent orchestration. The application creates AI-powered investment analysis reports by combining financial data analysis, news sentiment analysis, and technical charting.

## Architecture

The application uses a multi-agent system with specialized roles:
- **Financial Analyst**: Retrieves and analyzes financial metrics (P/E, PBR, dividend yield, etc.)
- **News Analyst**: Searches and analyzes recent news and social media sentiment 
- **Technical Analyst**: Generates price charts with 30-day predictions using linear regression
- **Report Writer**: Synthesizes all analyses into a comprehensive investment report

The workflow is orchestrated using LangGraph with sequential processing: Financial → News → Technical → Report.

## Dependencies and Environment

- Python 3.12+ required
- Uses `uv` for dependency management (uv.lock present)
- Key dependencies: Streamlit, LangChain, LangGraph, OpenAI, yfinance, Tavily, matplotlib, scikit-learn
- Requires API keys for OpenAI and Tavily (for search functionality)

## Development Commands

**Install dependencies:**
```bash
uv sync
```

**Run the application:**
```bash
uv run streamlit run main.py
```

## Configuration

API keys are configured via:
1. `.env` file (preferred): `OPENAI_API_KEY` and `TAVILY_API_KEY`
2. Fallback: Manual input through sidebar UI when .env keys are unavailable

Create a `.env` file in the project root with:
```
OPENAI_API_KEY=your_openai_api_key_here
TAVILY_API_KEY=your_tavily_api_key_here
```

## Key Implementation Details

- Korean language support with NanumGothic font handling for matplotlib charts
- Charts are saved to `charts/` directory with timestamped filenames
- Financial data sourced from yfinance library
- News/social sentiment via Tavily search API
- All user-facing text and prompts are in Korean
- Error handling implemented for font loading, API failures, and missing data