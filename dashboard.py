#!/usr/bin/env python3
"""Root wrapper to run the Streamlit dashboard from the repository root.

Usage:
  streamlit run dashboard.py
"""

from importlib import import_module


def main():
    import_module("motor_health_ai.dashboard")


if __name__ == "__main__":
    main()
