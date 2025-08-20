import argparse
from src.agent_autogen import AutoGenRunner

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--goal", required=True)
    args = parser.parse_args()
    AutoGenRunner().run(args.goal)
