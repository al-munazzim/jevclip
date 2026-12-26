import argparse
import math
import os
import sys

from . import labels, pipeline, reel, rubric, snu, subtitles
from .jev import MODEL, JevClient
from .llm import ChatLLM
from .store import Store

DEFAULT_DB = os.environ.get("JEVCLIP_DB", "~/.jevclip/cache.db")


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="jevclip",
        description="Keep the valuable parts of a video: judged timeline, cited summary, highlight reel, "
                    "and the full video minus what is surely worthless.",
    )
    ap.add_argument("--db", default=DEFAULT_DB, help="cache of transcripts and Jev answers (env JEVCLIP_DB)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("run", help="video(s), subtitle or script file(s), or a directory of them")
    p.add_argument("paths", nargs="+")
    p.add_argument("--subs", help="subtitles or a .txt/.md script for a single video (default: found next to it)")
    p.add_argument("--title", help="title for a single video (default: file name)")
    p.add_argument("--focus", action="append", default=[], metavar="TEXT",
                   help="what you care about; segments unrelated to every focus are dropped (repeatable, max %d)"
                   % rubric.MAX_FOCUS)
    p.add_argument("--out", default="jevclip-out", help="output folder (default ./jevclip-out)")
    p.add_argument("--max-seconds", type=float, default=180.0,
                   help="highlight reel budget in seconds; 0 keeps every valuable segment")
    p.add_argument("--no-full", action="store_true",
                   help="skip full.mp4, the whole video with only the surely worthless segments taken out")
    p.add_argument("--threshold", type=float, default=rubric.Policy.threshold,
                   help="minimum value to keep a segment (provisional default)")
    p.add_argument("--segment-seconds", type=float, default=subtitles.TARGET)
    p.add_argument("--model", default=MODEL)
    p.add_argument("--no-cut", action="store_true", help="timeline and summary only")
    p.add_argument("--no-summary", action="store_true", help="skip the summary model")
    p.add_argument("--fast", action="store_true",
                   help="hardware H.264, macOS only (VideoToolbox): larger files, and on Apple Silicon "
                        "only a little faster, at 1080p and above; elsewhere the default encoder is used")
    p.add_argument("--no-reuse", action="store_true", help="call Jev even for segments already judged")

    p = sub.add_parser("snu", help="derive Semantic Narrative Units by scoring boundaries with Jev")
    p.add_argument("paths", nargs="+")
    p.add_argument("--subs", help="subtitles or a .txt/.md script for a single video (default: found next to it)")
    p.add_argument("--title", help="title for a single video (default: file name)")
    p.add_argument("--out", default="jevclip-snu-out", help="output folder (default ./jevclip-snu-out)")
    p.add_argument("--threshold", type=float, default=0.60,
                   help="minimum boundary probability to cut (provisional default 0.60)")
    p.add_argument("--min-confidence", type=float, default=0.0,
                   help="minimum relation confidence to cut (default 0.0)")
    p.add_argument("--require-complete", type=float, default=0.50,
                   help="minimum before/after completeness scores to cut (default 0.50)")
    p.add_argument("--soft-threshold", type=float,
                   help="also cut soft_transition boundaries at or above this probability")
    p.add_argument("--max-snu-seconds", type=float, default=0.0,
                   help="mark longer SNUs unresolved; never force a cut unless --force-max-snu is set")
    p.add_argument("--force-max-snu", action="store_true",
                   help="explicitly permit low-quality cuts at --max-snu-seconds; mark them forced in the report")
    p.add_argument("--ensure-partition", action="store_true",
                   help="opt-in bounded output-timestamp partition with marked fallback cuts")
    p.add_argument("--timing-margin", type=float, default=None,
                   help="interpolated-cut planning margin (default 0.15; requires --ensure-partition)")
    p.add_argument("--search-budget", type=int, default=8,
                   help="maximum Jev evaluations when refining one proposed SNU boundary (default 8)")
    p.add_argument("--min-snu-seconds", type=float, default=12.0,
                   help="avoid creating a timed SNU shorter than this many seconds (default 12; 0 disables)")
    p.add_argument("--window", type=int, default=8,
                   help="subtitle cues on each side of a proposed cut sent to Jev (default 8)")
    p.add_argument("--segment-seconds", type=float, default=subtitles.TARGET)
    p.add_argument("--model", default=MODEL)
    p.add_argument("--no-classify", action="store_true", help="skip per-SNU kind/standalone classification")
    p.add_argument("--no-reuse", action="store_true", help="call Jev even for cached boundary/SNU judgments")

    p = sub.add_parser("preview", help="preview clipped SNU embeds from a YouTube URL or local video")
    p.add_argument("source", help="YouTube URL or local video path")
    p.add_argument("--subs", help="timed subtitles for a local video")
    p.add_argument("--out", default="jevclip-preview-out")
    p.add_argument("--max-snu-seconds", type=float, default=90.0)
    p.add_argument("--threshold", type=float, default=.60)
    p.add_argument("--lang", default="de", help="YouTube caption language code (default de; e.g. en)")
    p.add_argument("--model", default=MODEL)
    p.add_argument("--no-serve", action="store_true", help="write HTML and exit without a browser/server")

    p = sub.add_parser("export", help="judged segments as JSONL with an empty keep/drop label")
    p.add_argument("path")

    p = sub.add_parser("eval", help="read labeled segments back and recommend a threshold")
    p.add_argument("path")
    p.add_argument("--max-error", type=float, default=0.1,
                   help="highest acceptable share of kept segments a human would drop")

    from . import word_auto, word_plan
    replay = sub.add_parser('word-plan', help='inspect or replay a timed SNU request offline')
    replay.add_argument('request')
    word_auto.configure(sub.add_parser('word-auto', allow_abbrev=False,
                                       help='size or explicitly score a timed SNU request'))
    args = ap.parse_args(argv)
    if args.cmd == 'word-plan':
        return word_plan.run(args.request)
    if args.cmd == 'word-auto':
        return word_auto.run(args)
    with Store(args.db) as store:
        if args.cmd == "export":
            n = labels.export(store, args.path)
            print("%d segments -> %s   fill in \"label\" with keep / drop" % (n, args.path))
            return 0
        if args.cmd == "eval":
            return _eval(args)
        if args.cmd == "snu":
            return _snu(store, args)
        if args.cmd == "preview":
            from .preview import run
            return run(store, args)
        return _run(store, args)


def _eval(args):
    report = labels.evaluate(labels.load(args.path), max_error=args.max_error)
    if not report["labeled"]:
        print("no labeled rows in %s (%d rows total)" % (args.path, report["total"]))
        return 1
    print("labeled %d of %d   agreement with current policy %.2f"
          % (report["labeled"], report["total"], report["agreement"]))
    print("\nthreshold  kept  error  recall")
    for s in report["sweep"]:
        mark = "  <- recommended (error <= %.2f)" % args.max_error if s["threshold"] == report["recommended"] else ""
        print("  %.2f    %4d   %.2f   %.2f%s" % (s["threshold"], s["kept"], s["error"], s["recall"], mark))
    if report["recommended"] is None:
        print("\nno threshold keeps error <= %.2f on this set" % args.max_error)
    return 0


def _snu(store, args):
    single = len(args.paths) == 1 and not os.path.isdir(args.paths[0])
    if (args.subs or args.title) and not single:
        print("--subs and --title apply to a single video", file=sys.stderr)
        return 2
    if args.window < 1:
        print("--window must be at least 1", file=sys.stderr)
        return 2
    if args.search_budget < 1:
        print("--search-budget must be at least 1", file=sys.stderr)
        return 2
    if not math.isfinite(args.max_snu_seconds) or args.max_snu_seconds < 0:
        print("--max-snu-seconds must be a finite non-negative number", file=sys.stderr)
        return 2
    if not math.isfinite(args.min_snu_seconds) or args.min_snu_seconds < 0:
        print("--min-snu-seconds must be a finite non-negative number", file=sys.stderr)
        return 2
    if args.force_max_snu and args.max_snu_seconds == 0:
        print("--force-max-snu requires a positive --max-snu-seconds", file=sys.stderr)
        return 2
    if args.ensure_partition and (args.max_snu_seconds <= 0 or args.force_max_snu):
        print("--ensure-partition requires positive --max-snu-seconds and excludes --force-max-snu", file=sys.stderr)
        return 2
    if args.timing_margin is not None and (not args.ensure_partition or
        not math.isfinite(args.timing_margin) or not 0 <= args.timing_margin < 1):
        print("--timing-margin requires --ensure-partition and a finite number in [0, 1)", file=sys.stderr)
        return 2
    items = pipeline.discover(args.paths, subs=args.subs, exclude=args.out)
    if not items:
        print("no videos or subtitle files found", file=sys.stderr)
        return 1
    client = JevClient(model=args.model)
    failed = 0
    try:
        for n, (video, subs) in enumerate(items, 1):
            print("[%d/%d] %s" % (n, len(items), os.path.basename(video or subs)))
            if subs is None:
                if args.ensure_partition:
                    from .snu_partition import clear_partition_artifacts
                    try:
                        clear_partition_artifacts(args.out, video)
                    except OSError as exc:
                        print("      failed to clear stale partition: %s" % exc)
                        failed += 1
                        continue
                print("      skipped: no subtitles or script next to it (.srt / .vtt / .json / .txt / .md with the same name)")
                failed += 1
                continue
            try:
                r = snu.process(store, client, video, subs, args.out, title=args.title,
                                target=args.segment_seconds, reuse=not args.no_reuse,
                                threshold=args.threshold, min_confidence=args.min_confidence,
                                require_complete=args.require_complete, window=args.window,
                                classify=not args.no_classify, soft_threshold=args.soft_threshold,
                                max_snu_seconds=args.max_snu_seconds,
                                force_max_snu=args.force_max_snu, search_budget=args.search_budget,
                                min_snu_seconds=args.min_snu_seconds,
                                ensure_partition=args.ensure_partition,
                                timing_margin=.15 if args.timing_margin is None else args.timing_margin)
            except (ValueError, RuntimeError, OSError) as exc:
                print("      failed: %s" % exc)
                failed += 1
                continue
            u = r["usage"]
            extra = []
            if r["reused"]:
                extra.append("%d judgments read from cache" % r["reused"])
            if r["errors"]:
                extra.append("errors: %s" % ", ".join(r["errors"]))
            if r.get("unresolved"):
                extra.append("%d uncertain SNU(s)" % r["unresolved"])
            if r.get("oversized_unresolved"):
                extra.append("%d oversized unresolved SNU(s)" % r["oversized_unresolved"])
            if r.get("forced"):
                extra.append(("%d fallback cut(s)" if args.ensure_partition else
                              "%d explicitly forced low-quality cut(s)") % r["forced"])
            if (args.ensure_partition and not r.get("partition_valid")) or (not args.ensure_partition and (
                    r["errors"] or r.get("oversized_unresolved") or
                    (r.get("unresolved") and not args.force_max_snu))):
                failed += 1
            print("      %d candidates, %d accepted cuts, %d %s cuts → %d SNUs" % (
                r["candidates"], r["cuts"] - r.get("forced", 0), r.get("forced", 0),
                "fallback" if args.ensure_partition else "forced", r["snus"]))
            print("      Jev %d requests $%.4f%s → %s/" % (
                u["requests"], u["usd"], " · " + "; ".join(extra) if extra else "", r["folder"]))
    finally:
        client.close()
    u = client.usage
    print("\ntotal: %d item(s), Jev %d requests, %d input tokens, $%.4f%s" % (
        len(items), u["requests"], u["input_tokens"], u["usd"],
        ", %d failed/skipped/incomplete" % failed if failed else ""))
    return 1 if failed else 0


def _run(store, args):
    if len(args.focus) > rubric.MAX_FOCUS:
        print("at most %d --focus" % rubric.MAX_FOCUS, file=sys.stderr)
        return 2
    single = len(args.paths) == 1 and not os.path.isdir(args.paths[0])
    if (args.subs or args.title) and not single:
        print("--subs and --title apply to a single video", file=sys.stderr)
        return 2

    items = pipeline.discover(args.paths, subs=args.subs, exclude=args.out)
    if not items:
        print("no videos or subtitle files found", file=sys.stderr)
        return 1
    fast = args.fast and not args.no_cut and _fast_available()
    client = JevClient(model=args.model)
    llm = None if args.no_summary else ChatLLM.from_env()
    policy = rubric.Policy(threshold=args.threshold)
    failed = 0
    try:
        for n, (video, subs) in enumerate(items, 1):
            print("[%d/%d] %s" % (n, len(items), os.path.basename(video or subs)))
            if subs is None:
                print("      skipped: no subtitles or script next to it (.srt / .vtt / .json / .txt / .md with the same name)")
                failed += 1
                continue
            try:
                r = pipeline.process(store, client, video, subs, args.out, focus=args.focus, policy=policy,
                                     max_seconds=args.max_seconds, llm=llm, cut_video=not args.no_cut,
                                     fast=fast, reuse=not args.no_reuse, title=args.title,
                                     target=args.segment_seconds, full=not args.no_full)
            except (ValueError, RuntimeError, OSError) as exc:
                print("      failed: %s" % exc)
                failed += 1
                continue
            line = "      %d 段 → 有价值 %d 段" % (r["segments"], r["kept"])
            if r["timed"]:
                line += "（%s）" % subtitles.fmt_time(r["kept_seconds"])
            if not r["timed"]:
                line += " · 文字稿没有时间点，出总结和取舍，不剪视频"
            elif video is None:
                line += " · 只有字幕，未剪视频"
            print(line)
            if r["reel"]:
                print("      高亮 %d 段（%s），含 %d/%d 个有价值片段 → highlights.mp4" % (
                    r["clips"], subtitles.fmt_time(r["reel_seconds"]), r["reel_segments"], r["kept"]))
            if r["full"]:
                print("      去水完整版 %s，删掉 %d 段（%s） → full.mp4" % (
                    subtitles.fmt_time(r["full_seconds"]), r["full_removed"],
                    subtitles.fmt_time(r["full_removed_seconds"])))
            elif r["full_note"]:
                print("      去水完整版：%s" % r["full_note"])
            extra = []
            if r["reused"]:
                extra.append("%d 段读缓存" % r["reused"])
            if r["undecided"]:
                extra.append("%d 段未判断（%s）" % (r["undecided"], ", ".join(r["errors"])))
                failed += 1
            if r["summary_note"]:
                extra.append(r["summary_note"])
            if r["unknown_citations"]:
                extra.append("总结里删掉 %d 处无效引用" % len(r["unknown_citations"]))
            if r["full_between"]:
                extra.append("%d 段没进总结但有具体内容，留在完整版里（报告里列出）" % len(r["full_between"]))
            if r["summary_uncovered"]:
                extra.append("总结漏了 %d 个有价值片段（报告里列出）" % len(r["summary_uncovered"]))
            if r["flagged"]:
                extra.append("总结里 %d 行的数字或英文名称在引用处找不到，已标 ⚠" % r["flagged"])
            u = r["usage"]
            print("      Jev %d 次请求 $%.4f%s → %s/"
                  % (u["requests"], u["usd"], "  · " + "；".join(extra) if extra else "", r["folder"]))
    finally:
        client.close()
    u = client.usage
    print("\ntotal: %d video(s), Jev %d requests, %d input tokens, $%.4f%s"
          % (len(items), u["requests"], u["input_tokens"], u["usd"],
             ", %d failed/skipped/incomplete" % failed if failed else ""))
    return 1 if failed else 0


def _fast_available():
    try:
        if reel.can_fast():
            return True
    except RuntimeError:  # no ffmpeg at all; each video says so when it is cut
        return False
    print("--fast 要用 macOS 的 VideoToolbox，这台机器的 ffmpeg 没有，改用默认编码 libx264", file=sys.stderr)
    return False


if __name__ == "__main__":
    raise SystemExit(main())
