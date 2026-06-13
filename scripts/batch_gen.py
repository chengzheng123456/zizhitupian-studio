#!/usr/bin/env python3
"""zizhitupian-studio: batch multi-size image generation with concurrency."""
import argparse, json, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any
from urllib import error, request

SCRIPT_DIR = Path(__file__).resolve().parent
with open(SCRIPT_DIR / "config.json", encoding="utf-8") as f:
    CONFIG = json.load(f)

def get_api_key():
    t = os.environ.get("AGNES_API_KEY") or os.environ.get("AGNES_TOKEN")
    if not t:
        raise SystemExit("Set AGNES_API_KEY env var")
    return t

def sanitize_dirname(s, maxlen=30):
    s = re.sub(r'[<>:"|?*]', "", s.strip())
    s = s.replace("/", "_").replace("\\", "_")
    s = re.sub(r"\s+", "_", s)
    return (s[:maxlen].rstrip("_") or "unnamed")

def extract_scenario(filename):
    parts = Path(filename).stem.rsplit("_", 1)
    return parts[1] if len(parts) == 2 and parts[1] else Path(filename).stem

def collect_urls(value):
    urls = []
    if isinstance(value, dict):
        for k, v in value.items():
            if k in ("url", "image_url") and isinstance(v, str) and v.startswith(("http://", "https://")):
                urls.append(v)
            else:
                urls.extend(collect_urls(v))
    elif isinstance(value, list):
        for item in value:
            urls.extend(collect_urls(item))
    return urls

def generate_one(prompt, sz, api_key, dry_run=False):
    payload = json.dumps({
        "model": CONFIG["api"]["model"],
        "prompt": prompt,
        "size": sz,
        "extra_body": {"response_format": "url"}
    }, ensure_ascii=False).encode()
    if dry_run:
        return {"status": "dry_run", "size": sz, "preview": prompt[:60], "elapsed": 0}
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    req = request.Request(CONFIG["api"]["endpoint"], data=payload, headers=headers, method="POST")
    t0 = time.time()
    try:
        with request.urlopen(req, timeout=CONFIG["api"]["timeout"]) as resp:
            data = json.loads(resp.read().decode())
        urls = collect_urls(data)
        return {"status": "ok", "urls": urls, "elapsed": round(time.time() - t0, 1)}
    except error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        return {"status": "error", "error": str(e.code), "urls": [], "elapsed": round(time.time() - t0, 1)}
    except Exception as e:
        return {"status": "error", "error": str(e), "urls": [], "elapsed": round(time.time() - t0, 1)}

def download_url(url, path, timeout=180):
    try:
        with request.urlopen(url, timeout=timeout) as resp:
            path.write_bytes(resp.read())
        return True
    except Exception as e:
        print(f"  DOWNLOAD FAIL: {path.name}: {e}", file=sys.stderr)
        return False

def main():
    p = argparse.ArgumentParser(description="zizhitupian-studio batch generator")
    p.add_argument("prompt_file", help="Text file, one prompt per line")
    p.add_argument("--size", action="append", help="Override default sizes")
    p.add_argument("--output-root", default=None)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--no-download", action="store_true")
    p.add_argument("--workers", type=int, default=3, help="Concurrent API workers (default: 3)")
    p.add_argument("--no-parallel", action="store_true", help="Disable parallel generation")
    args = p.parse_args()
    pf = Path(args.prompt_file).expanduser().resolve()
    if not pf.exists():
        raise SystemExit(f"File not found: {pf}")
    lines = pf.read_text(encoding="utf-8").split("\n")
    prompts = [x.strip() for x in lines if x.strip() and not x.strip().startswith("#")]
    if not prompts:
        raise SystemExit("No valid prompts found")
    scenario = extract_scenario(pf.name)
    sizes = args.size if args.size else CONFIG["default_sizes"]
    output_root = Path(args.output_root or CONFIG["output_root"])
    api_key = get_api_key() if not args.dry_run else "x"

    for pi, prompt in enumerate(prompts, 1):
        dn = sanitize_dirname(prompt)
        print(f"\n{'='*50}\n[{pi}/{len(prompts)}] {prompt[:70]}\n{'='*50}")

        if args.no_parallel or len(sizes) <= 1:
            # sequential
            for sz in sizes:
                lbl = CONFIG["size_labels"].get(sz, sz)
                print(f"  -> {sz} ({lbl})", end="", flush=True)
                r = generate_one(prompt, sz, api_key, dry_run=args.dry_run)
                handle_result(r, prompt, sz, scenario, dn, output_root, args, sizes.index(sz), len(sizes))
        else:
            # concurrent
            t0 = time.time()
            with ThreadPoolExecutor(max_workers=args.workers) as executor:
                futures = {
                    executor.submit(generate_one, prompt, sz, api_key, args.dry_run): sz
                    for sz in sizes
                }
                for future in as_completed(futures):
                    sz = futures[future]
                    r = future.result()
                    lbl = CONFIG["size_labels"].get(sz, sz)
                    print(f"  -> {sz} ({lbl}) [{r['elapsed']}s]")
                    handle_result(r, prompt, sz, scenario, dn, output_root, args, 0, 0)
            print(f"  Total: {round(time.time()-t0,1)}s (parallel)")

    print(f"\nDone: {len(prompts)} prompts x {len(sizes)} sizes")

def handle_result(r, prompt, sz, scenario, dn, output_root, args, _idx, _total):
    if not args.dry_run:
        rec = {
            "time": time.strftime("%Y-%m-%d %H:%M:%S"),
            "prompt": prompt, "size": sz, "scenario": scenario,
            "status": r["status"], "elapsed": r.get("elapsed", 0),
            "error": r.get("error", "")
        }
        lp = SCRIPT_DIR.parent / "data" / "history.jsonl"
        lp.parent.mkdir(parents=True, exist_ok=True)
        with open(lp, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    if r["status"] == "dry_run":
        print(f"    [DRY-RUN] {r['preview']}")
    elif r["status"] == "ok":
        if not args.no_download and r["urls"]:
            od = output_root / scenario / sz / dn
            od.mkdir(parents=True, exist_ok=True)
            for ui, u in enumerate(r["urls"]):
                fp = od / f"{ui+1:02d}.png"
                if download_url(u, fp):
                    print(f"    Saved: {fp}")
        else:
            for u in r.get("urls", []):
                print(f"    URL: {u}")
    else:
        print(f"    ERR: {r.get('error')}")

if __name__ == "__main__":
    main()
