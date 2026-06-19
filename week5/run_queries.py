from app.agent import Agent

agent = Agent("data/techcorp.db")

questions = [
    "What is the expense receipt requirement?",
]

for i, q in enumerate(questions, 1):
    input(f"\n[{i}/{len(questions)}] Press Enter to ask: {q}")
    r = agent.query(q)
    print(f"Answer: {r['answer']}")
    print(f"Cost: ${r['cost']:.6f}")

print(f"\nTotal cost:    ${agent.total_cost:.6f}")
print(f"Total queries: {agent.queries_run}")
