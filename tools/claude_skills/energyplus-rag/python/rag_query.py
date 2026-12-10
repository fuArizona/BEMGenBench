#!/usr/bin/env python3
"""
rag_query.py — self-contained ChromaDB RAG query tool for the energyplus-rag skill.
No MCP server required. Reads an existing PersistentClient ChromaDB database.

Subcommands
-----------
  query    --db PATH --query TEXT [--n N] [--collection NAME]
           Semantic search. Prints JSON with relevance-scored chunks.

  keyword  --db PATH --pattern TEXT [--max-matches N] [--collection NAME]
           Case-insensitive exact-substring search across every indexed chunk's
           raw text. Complements `query`: vector search ranks
           by semantic similarity and can bury a short, decisive sentence inside
           a large chunk dominated by unrelated content
           -- `keyword` finds it regardless of chunk size or ranking,
           whenever the exact field name / warning text is known. Best for
           object/field names and pasted `** Warning **`/`** Severe **` text;
           not useful for open-ended "how does X work" questions with no fixed
           phrase to anchor on -- use `query` for those.

  compound --db PATH --pattern TEXT --pattern TEXT [--pattern TEXT ...]
           [--window N] [--max-matches N] [--collection NAME]
           Proximity-ranked multi-term AND search. Finds chunks
           containing ALL given patterns (case-insensitive substring, same matching
           as `keyword`) and ranks them by how close together the patterns actually
           appear (span in characters between the nearest occurrence of each),
           tightest span first -- not by simple co-occurrence-anywhere-in-chunk.
           A naive "both patterns appear anywhere in this chunk" AND filter was
           tried first and found NOT to help on a real hard case (two
           common EnergyPlus terms that co-occur throughout the corpus barely
           narrowed 31 hits to 26). This subcommand's actual fix is proximity
           ranking, not just AND-filtering: two terms that are genuinely discussed
           together in one sentence sit far closer together than two terms that
           happen to both appear somewhere in the same multi-paragraph chunk for
           unrelated reasons, so the truly relevant chunk sorts near the top even
           when raw match_count stays high. Use when a single keyword call returns
           too many chunks to read through and a second, related term can narrow
           the search (e.g. an object name + a behavior word, or two terms from
           the same warning/sentence).

  list     --db PATH [--collection NAME]
           Lists all indexed documents. Prints JSON with doc count + chunk count.

Output
------
  Always prints a single JSON object to stdout.
  Errors are reported as {"error": "..."} with exit code 1.

Requirements
------------
  pip install chromadb
"""
import argparse
import json
import os
import sys


def _get_collection(db_path: str, collection_name: str):
    try:
        import chromadb
    except ImportError:
        _exit_error("chromadb is not installed. Run: pip install chromadb")

    if not os.path.exists(db_path):
        _exit_error(f"Database path not found: {db_path}")

    try:
        client = chromadb.PersistentClient(path=db_path)
        return client.get_collection(collection_name)
    except Exception as exc:
        _exit_error(f"Failed to open collection '{collection_name}' at '{db_path}': {exc}")


def _exit_error(msg: str):
    print(json.dumps({"error": msg}))
    sys.exit(1)


def cmd_query(args):
    col = _get_collection(args.db, args.collection)
    total = col.count()

    if total == 0:
        print(json.dumps({
            "results_found": 0,
            "context_chunks": [],
            "note": "Knowledge base is empty. Index documents first."
        }))
        return

    n = min(args.n, total)
    try:
        results = col.query(query_texts=[args.query], n_results=n)
    except Exception as exc:
        _exit_error(f"Query failed: {exc}")

    chunks = []
    if results and results.get("documents"):
        docs = results["documents"][0]
        metas = results["metadatas"][0]
        distances = results.get("distances", [[None] * len(docs)])[0]
        for doc, meta, dist in zip(docs, metas, distances):
            entry = {
                "content": doc,
                "source": os.path.basename(meta.get("source", "unknown")),
                "source_full": meta.get("source", "unknown"),
                "file_type": meta.get("type", "unknown"),
                "chunk_index": meta.get("chunk_index"),
            }
            if dist is not None:
                entry["relevance_score"] = round(1 / (1 + dist), 4)
            chunks.append(entry)

    print(json.dumps({"results_found": len(chunks), "context_chunks": chunks}, ensure_ascii=False))


def cmd_keyword(args):
    col = _get_collection(args.db, args.collection)
    try:
        all_items = col.get()
    except Exception as exc:
        _exit_error(f"Failed to fetch documents for keyword search: {exc}")

    docs = all_items.get("documents", []) or []
    metas = all_items.get("metadatas", []) or []
    pattern = args.pattern
    pattern_lower = pattern.lower()

    matches = []
    for doc, meta in zip(docs, metas):
        if not doc:
            continue
        doc_lower = doc.lower()
        idx = doc_lower.find(pattern_lower)
        if idx == -1:
            continue
        # A short, human-checkable snippet centered on the first hit -- enough
        # to judge relevance without dumping the whole (possibly large) chunk.
        start = max(0, idx - 150)
        end = min(len(doc), idx + len(pattern) + 150)
        snippet = doc[start:end]
        matches.append({
            "source": os.path.basename(meta.get("source", "unknown")),
            "source_full": meta.get("source", "unknown"),
            "chunk_index": meta.get("chunk_index"),
            "occurrences_in_chunk": doc_lower.count(pattern_lower),
            "snippet": snippet,
        })

    matches.sort(key=lambda m: (m["source"], m["chunk_index"] if m["chunk_index"] is not None else 0))

    max_matches = args.max_matches
    truncated = len(matches) > max_matches
    print(json.dumps({
        "pattern": pattern,
        "match_count": len(matches),
        "matches": matches[:max_matches],
        "truncated": truncated,
    }, ensure_ascii=False))


def cmd_compound(args):
    col = _get_collection(args.db, args.collection)
    try:
        all_items = col.get()
    except Exception as exc:
        _exit_error(f"Failed to fetch documents for compound search: {exc}")

    docs = all_items.get("documents", []) or []
    metas = all_items.get("metadatas", []) or []
    patterns = args.pattern
    patterns_lower = [p.lower() for p in patterns]
    window = args.window

    matches = []
    for doc, meta in zip(docs, metas):
        if not doc:
            continue
        doc_lower = doc.lower()

        # Every pattern must occur at least once in this chunk (all occurrence
        # positions collected, not just the first) or the chunk is not a candidate.
        occ_lists = []
        all_present = True
        for p in patterns_lower:
            positions = []
            start = 0
            while True:
                idx = doc_lower.find(p, start)
                if idx == -1:
                    break
                positions.append(idx)
                start = idx + 1
            if not positions:
                all_present = False
                break
            occ_lists.append(positions)
        if not all_present:
            continue

        # Find the tightest window that contains at least one occurrence of every
        # pattern: anchor on each occurrence of the first pattern, pick the nearest
        # occurrence of every other pattern to that anchor, and keep the anchor
        # that minimizes the resulting span. This is what actually distinguishes
        # "these terms are discussed together" from "these terms both happen to
        # appear somewhere in this chunk" -- a naive AND-filter (see docstring
        # above) cannot tell the two apart at all.
        best_span = None
        best_positions = None
        for anchor in occ_lists[0]:
            chosen = [anchor]
            for other_positions in occ_lists[1:]:
                nearest = min(other_positions, key=lambda x: abs(x - anchor))
                chosen.append(nearest)
            span = max(chosen) - min(chosen)
            if best_span is None or span < best_span:
                best_span = span
                best_positions = chosen

        if best_span is None or best_span > window:
            continue  # patterns present, but never close enough together

        pstart = min(best_positions)
        pend = max(best_positions) + max(len(p) for p in patterns)
        snip_start = max(0, pstart - 100)
        snip_end = min(len(doc), pend + 100)
        matches.append({
            "source": os.path.basename(meta.get("source", "unknown")),
            "source_full": meta.get("source", "unknown"),
            "chunk_index": meta.get("chunk_index"),
            "span_chars": best_span,
            "snippet": doc[snip_start:snip_end],
        })

    # Tightest span first -- the strongest evidence the terms are actually
    # related in this chunk, not coincidentally co-occurring in a large one.
    matches.sort(key=lambda m: (m["span_chars"], m["source"], m["chunk_index"] or 0))

    max_matches = args.max_matches
    truncated = len(matches) > max_matches
    print(json.dumps({
        "patterns": patterns,
        "window": window,
        "match_count": len(matches),
        "matches": matches[:max_matches],
        "truncated": truncated,
    }, ensure_ascii=False))


def cmd_list(args):
    col = _get_collection(args.db, args.collection)
    try:
        all_items = col.get()
    except Exception as exc:
        _exit_error(f"Failed to list documents: {exc}")

    sources: dict = {}
    for meta in all_items.get("metadatas", []) or []:
        src = meta.get("source", "unknown")
        sources[src] = sources.get(src, 0) + 1

    docs = [
        {"file": os.path.basename(src), "path": src, "chunks": cnt}
        for src, cnt in sorted(sources.items())
    ]
    print(json.dumps({
        "total_documents": len(docs),
        "total_chunks": sum(d["chunks"] for d in docs),
        "documents": docs
    }, ensure_ascii=False))


def main():
    # Force UTF-8 stdout: retrieved doc chunks (LaTeX-sourced) routinely contain
    # characters outside the default Windows console codepage (cp1252) -- degree
    # signs, en/em dashes, Greek letters -- and json.dumps(..., ensure_ascii=False)
    # writes them as literal UTF-8, which crashes print() with UnicodeEncodeError
    # on an unconfigured Windows console. reconfigure() is Python 3.7+; guard it
    # in case stdout has already been replaced with a stream that doesn't support it.
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass

    parser = argparse.ArgumentParser(
        description="ChromaDB RAG query tool for energyplus-rag skill"
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    # query subcommand
    p_query = sub.add_parser("query", help="Semantic search")
    p_query.add_argument("--db", required=True, help="Path to ChromaDB directory")
    p_query.add_argument("--query", required=True, help="Search query text")
    p_query.add_argument("--n", type=int, default=5, help="Number of results (default 5)")
    p_query.add_argument("--collection", default="local_knowledge_base",
                         help="ChromaDB collection name")

    # keyword subcommand
    p_keyword = sub.add_parser("keyword", help="Exact-substring search across all indexed chunk text")
    p_keyword.add_argument("--db", required=True, help="Path to ChromaDB directory")
    p_keyword.add_argument("--pattern", required=True,
                           help="Exact text to find (case-insensitive substring match)")
    p_keyword.add_argument("--max-matches", type=int, default=40,
                           help="Maximum matches to return (default 40; a common-but-not-extremely-common term like a day-"
                                "type name can legitimately hit 28-37 chunks, which the old "
                                "default silently truncated away the useful one from)")
    p_keyword.add_argument("--collection", default="local_knowledge_base",
                           help="ChromaDB collection name")

    # compound subcommand
    p_compound = sub.add_parser("compound", help="Proximity-ranked multi-term AND search")
    p_compound.add_argument("--db", required=True, help="Path to ChromaDB directory")
    p_compound.add_argument("--pattern", required=True, action="append",
                            help="Text that must appear (case-insensitive substring). "
                                 "Repeat for each term, e.g. --pattern A --pattern B (2+ required).")
    p_compound.add_argument("--window", type=int, default=300,
                            help="Maximum character span between the nearest occurrence of "
                                 "each pattern for a chunk to count as a match (default 300 -- "
                                 "roughly one to two sentences; lower it for a stricter "
                                 "'same sentence' match, raise it for a looser 'same paragraph' one)")
    p_compound.add_argument("--max-matches", type=int, default=40,
                            help="Maximum matches to return (default 40, same rationale as keyword)")
    p_compound.add_argument("--collection", default="local_knowledge_base",
                            help="ChromaDB collection name")

    # list subcommand
    p_list = sub.add_parser("list", help="List indexed documents")
    p_list.add_argument("--db", required=True, help="Path to ChromaDB directory")
    p_list.add_argument("--collection", default="local_knowledge_base",
                        help="ChromaDB collection name")

    args = parser.parse_args()

    if args.cmd == "query":
        cmd_query(args)
    elif args.cmd == "keyword":
        cmd_keyword(args)
    elif args.cmd == "compound":
        if len(args.pattern) < 2:
            _exit_error("compound requires at least 2 --pattern arguments")
        cmd_compound(args)
    elif args.cmd == "list":
        cmd_list(args)


if __name__ == "__main__":
    main()
