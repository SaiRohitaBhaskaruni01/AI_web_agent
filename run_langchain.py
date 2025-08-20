import argparse
from src.agent_langchain import LCAgentRunner

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--goal", required=True)
    args = parser.parse_args()
    LCAgentRunner().run(args.goal)
