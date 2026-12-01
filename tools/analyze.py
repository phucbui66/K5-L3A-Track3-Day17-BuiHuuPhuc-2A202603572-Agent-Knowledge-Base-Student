"""Reproduce corpus and retrieval experiments without an API key.

Run: python -m tools.analyze
Output: out/offline_analysis.json (measurements, not LLM benchmark scores).
"""
from __future__ import annotations

import json
from collections import Counter

import networkx as nx

from kb import config, graph_rag
from kb.benchmark import load_questions, page_recall
from kb.compile_wiki import find_near_duplicates, shingles
from kb.crawl import load_pages
from kb.graph_build import deterministic_layer, derived_layer, evidence_ok
from kb.retriever import get_retriever


def main():
    pages = load_pages()
    questions = load_questions()
    ordered = sorted(pages, key=lambda page: len(page["markdown"]))
    symbols = Counter(symbol for page in pages for symbol in set(page["symbols"]))
    duplicates = find_near_duplicates(pages)
    near_pairs = []
    grams = {page["slug"]: shingles(page["markdown"]) for page in pages}
    for i, left in enumerate(pages):
        for right in pages[i + 1:]:
            if left["section"] == right["section"]:
                continue
            a, b = grams[left["slug"]], grams[right["slug"]]
            if a | b and len(a & b) / len(a | b) >= 0.5:
                near_pairs.append([left["slug"], right["slug"]])
    retrieval = []
    for question in questions:
        result = {"id": question["id"], "type": question["type"], "gold": question["gold_pages"]}
        for strategy in ("fixed", "heading"):
            chunks = get_retriever(strategy).search(question["question"], 6)
            sources = list(dict.fromkeys(chunk["slug"] for chunk in chunks))
            result[strategy] = {"pages": sources, "recall": page_recall(sources, result["gold"])}
        retrieval.append(result)
    graph = nx.MultiDiGraph()
    deterministic_layer(graph, pages)
    derived_layer(graph)
    # Analyze the conflict question without inserting its id or gold pages into retrieval.
    conflict = next(question for question in questions if question["type"] == "conflict")
    start = graph_rag.seeds(conflict["question"], graph)
    nodes, edges = graph_rag.expand(graph, start)
    context, cited = graph_rag.textualize(graph, conflict["question"], nodes, edges)
    cutoff = graph_rag.HUB_DEGREE
    try:
        graph_rag.HUB_DEGREE = float("inf")
        all_nodes, all_edges = graph_rag.expand(graph, start)
    finally:
        graph_rag.HUB_DEGREE = cutoff
    # Demonstrate a limitation of token-overlap evidence checks with a sentence
    # whose words are rearranged: lexical acceptance cannot prove a relation.
    quote_example = None
    for page in pages:
        words = page["markdown"].split()[:15]
        quote = " ".join(reversed(words))
        if len(words) == 15 and quote.lower() not in page["markdown"].lower() and evidence_ok(quote, page["markdown"]):
            quote_example = {"source": page["slug"], "rearranged_quote": quote, "accepted": True}
            break
    result = {
        "pages": len(pages), "sections": dict(Counter(page["section"] for page in pages)),
        "shortest": {"slug": ordered[0]["slug"], "characters": len(ordered[0]["markdown"])},
        "longest": {"slug": ordered[-1]["slug"], "characters": len(ordered[-1]["markdown"])},
        "top_symbols": symbols.most_common(10), "duplicate_pages": duplicates,
        "near_duplicate_pairs": near_pairs, "question_types": dict(Counter(q["type"] for q in questions)),
        "chunk_counts": {s: len(get_retriever(s).chunks) for s in ("fixed", "heading")},
        "retrieval": retrieval,
        "graph": {"nodes": len(graph), "edges": graph.number_of_edges(),
                  "node_types": dict(Counter(data["type"] for _, data in graph.nodes(data=True))),
                  "relations": dict(Counter(data["relation"] for *_, data in graph.edges(data=True))),
                  "layers": dict(Counter(data["layer"] for *_, data in graph.edges(data=True)))},
        "conflict_subgraph": {"question_id": conflict["id"], "seeds": start,
                              "nodes": len(nodes), "edges": len(edges),
                              "reached_pages": sorted(n[5:] for n in nodes if n.startswith("page:")),
                              "cited_pages": cited, "context_characters": len(context),
                              "without_cutoff_nodes": len(all_nodes), "without_cutoff_edges": len(all_edges)},
        "evidence_filter_counterexample": quote_example,
        "llm_benchmark_status": "Not run: provider authentication is required.",
    }
    output = config.OUT / "offline_analysis.json"
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({key: result[key] for key in ("pages", "sections", "shortest", "longest", "chunk_counts", "graph")}, indent=2))
    for strategy in ("fixed", "heading"):
        recalls = [r[strategy]["recall"] for r in retrieval if r[strategy]["recall"] is not None]
        print(f"{strategy}: mean recall={sum(recalls) / len(recalls):.4f}; "
              f"any gold={sum(value > 0 for value in recalls)}/{len(recalls)}; "
              f"all gold={sum(value == 1 for value in recalls)}/{len(recalls)}")
    print(f"Duplicates: {len(duplicates)} pages; {len(near_pairs)} cross-section pairs")
    print(f"Wrote {output}")


if __name__ == "__main__":
    main()
