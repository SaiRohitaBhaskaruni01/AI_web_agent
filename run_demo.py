import argparse
from src.agent import Agent

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--goal", type=str, required=True)
    args = parser.parse_args()
    Agent().run(args.goal)
