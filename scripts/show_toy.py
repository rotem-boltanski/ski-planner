from ski_planner.graph import load_graph

graph = load_graph("data/toy_resort.json")

print("nodes:", len(graph.nodes))
print("edges:", len(graph.edges))

print("edges that are not open:")
for edge in graph.edges:
    if edge.status != "open":
        print(edge.source, "->", edge.target, "|", edge.status)