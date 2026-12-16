"""Regenerate the bounded demonstration from the real module; no network or dependencies."""
from __future__ import annotations

import argparse
from base64 import b64encode
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys


BASE = Path(__file__).resolve().parent


def safe_dump(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).replace("<", "\\u003c")


def data_url(blob, kind="application/json"):
    return f"data:{kind};base64," + b64encode(blob).decode("ascii")


def run(runtime, *args):
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    done = subprocess.run(
        [sys.executable, "-B", "-m", "eureka_sampling", *map(str, args)],
        cwd=runtime, env=env, check=True, capture_output=True,
        encoding="utf-8", timeout=25,
    )
    return json.loads(done.stdout)


def read_result(directory, actual):
    path = directory / "result.json"
    raw = path.read_bytes()
    if json.loads(raw) != {k: v for k, v in actual.items() if k != "receipt_sha256"}:
        raise ValueError("CLI stdout and sealed result differ")
    return raw


def model_output(work, runtime):
    plan = BASE / "clock-plan.json"
    lock, dev, holdout = (work / name for name in ("locked", "development", "visible-holdout"))
    run(runtime, "lock", plan, lock)
    assessment = run(runtime, "search", lock, "dev", dev)
    second = run(runtime, "search", lock, "holdout", holdout, "--development", dev)
    dev_bytes, holdout_bytes = read_result(dev, assessment), read_result(holdout, second)
    for path in (lock,dev,holdout):
        run(runtime, "verify", path)
    data = {}
    for case in assessment["cases"]:
        if not case["complete"] or case["examined_count"] != case["legal_count"]:
            raise ValueError("the teaching screen requires complete evidence")
        arms = {}
        for name, arm_key in (("lcm","max_lcm"), ("prefix","max_prefix")):
            arm = case[arm_key]
            independent_cli_path = run(runtime, "probe", 24, *arm["rates"])
            for key in ("rates","lcm","unique_prefix_max","collision_pairs","first_collision","tested_upper"):
                if arm[key] != independent_cli_path[key]:
                    raise ValueError(f"search vs probe disagree: {key}")
            collision = arm["first_collision"]
            if collision:
                for frequency in (collision["lower"], collision["upper"]):
                    exact = run(runtime, "truth", frequency, *arm["rates"])
                    if exact["signature"] != collision["signature"]:
                        raise ValueError("search witness vs per-frequency truth disagrees")
            arms[name] = {**arm, "cost": sum(arm["rates"])}
        data[case["id"]] = {"arms": arms, "gain": case["prefix_gain_vs_lex_lcm"],
                             "ties_gain": case["prefix_gain_vs_best_lcm_tie"],
                             "work": case["shared_signature_cells"], "legal_count": case["legal_count"]}
    a,b = data["cap12"]["arms"].values()
    if (a["rates"],a["unique_prefix_max"],a["collision_pairs"]) != ([5,7],5,18):
        raise ValueError("default LCM proof changed; revisit the teaching copy")
    if (b["rates"],b["unique_prefix_max"],b["collision_pairs"]) != ([4,7],8,18):
        raise ValueError("default prefix proof changed; revisit the teaching copy")
    if data["cap5"]["gain"] != 0 or second["cases"][0]["prefix_gain_vs_lex_lcm"] != 0:
        raise ValueError("no-change control no longer ties")
    return data, dev_bytes, holdout_bytes, plan.read_bytes()


def render(result, develop, holdout, plan_bytes):
    css = (BASE / "counterexample.css").read_text(encoding="utf-8")
    js = (BASE / "counterexample.js").read_text(encoding="utf-8")
    integrity = b64encode(sha256(js.encode()).digest()).decode("ascii")
    cap = result["cap12"]
    arm = cap["arms"]["lcm"]
    c = arm["first_collision"]
    a,b = c["lower"],c["upper"]
    def option(mode, label, checked):
        info = cap["arms"][mode]
        rates = " + ".join(map(str, info["rates"]))
        return f"""<label class="pick"><input name="method" type="radio" id="{mode}-pick" disabled{checked}><span class="metric">
          <span class="method">{label}</span>
          <strong id="{mode}-range">{range_html(info)}</strong>
          <small><span id="{mode}-rates">{rates}</span> 次/秒；合计 <span id="{mode}-sum">{info["cost"]}</span></small>
          <small>LCM <span id="{mode}-lcm">{info["lcm"]}</span> · <span id="{mode}-pairs">{info["collision_pairs"]}</span> 个碰撞对</small>
        </span></label>"""
    def range_html(row):
        return f"0–{row['unique_prefix_max']} Hz"
    def row(i,rate,signature):
        return f"""<tr><th scope="row" id="rate-{i}">{rate} 次/秒</th><td class="num" id="low-{i}">{a%rate} → {signature}</td><td class="num same" id="high-{i}">{b%rate} → {signature}</td></tr>"""
    rows = "\n".join(row(i,rate,c["signature"][i]) for i,rate in enumerate(arm["rates"]))
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-{integrity}'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>两只钟，为什么会听成一个频率？｜Alias Counterexample Lab</title>
<style>{css}</style></head><body>
<header class="mast"><div class="mast-inner"><span class="wordmark">双钟实验室</span><span class="eyebrow">EUREKA　/　01</span></div></header>
<main>
  <section class="hero" aria-labelledby="title">
    <p class="ficha">信号实验 · 反例 01</p>
    <h1 id="title">两只钟，为什么会听成一个频率？</h1>
    <p class="lead">用两只钟去取样。只改每秒最多能取多少次，看选择采样率的两种办法，在哪个整数频率第一次分不出来。</p>
  </section>
  <section class="board" aria-label="调整预算并对照结果">
    <div class="controls"><label for="budget">总速率上限 <select id="budget" disabled><option value="cap12" selected>12 次/秒</option><option value="cap11">11 次/秒</option><option value="cap5">5 次/秒</option></select></label><p id="coverage">完整检查 {cap["legal_count"]} 组合法组合。</p><p>只选两只不同的钟，每只 2–7 次/秒</p></div>
    <div class="results">
       <fieldset><legend>可保证逐个区分的频率，从 0 Hz 起。选一张卡片核对反例。</legend><div class="metrics">
       {option("lcm","按共同周期选"," checked")}{option("prefix","选最长可分前缀","")}
       </div></fieldset>
       <p id="comparison" role="status">按可分前缀选多覆盖 3 个整数频率；0–24 Hz 内碰撞对并没有减少。</p>
    </div>
    <section class="witness" aria-labelledby="collision-title">
      <p class="ficha" id="selection" aria-live="polite">按共同周期的证据</p>
      <div id="collision">
        <h2 id="collision-title">{a} Hz 和 {b} Hz，竟在两路上都一样</h2>
        <table class="samples">
          <caption>每个频率对采样率取余，再折到 0 与采样率一半之间。</caption>
          <thead><tr><th scope="col">采样钟</th><th scope="col" id="frequency-a">{a} Hz</th><th scope="col" id="frequency-b">{b} Hz</th></tr></thead>
          <tbody>{rows}</tbody>
        </table>
        <p id="earliest">这是第一个出现的重复指纹（{c["signature"][0]}，{c["signature"][1]}）。之后也可能还有本来可区分的频率。</p>
      </div>
      <p id="no-collision" hidden>在已检查范围内没有遇到重复指纹；不能据此断言范围之外也可区分。</p>
      <div class="inspect">
        <a download="clock-plan.json" href="{data_url(plan_bytes)}">原始计划</a>
        <a download="development-result.json" href="{data_url(develop)}">完整比较结果</a>
        <a download="visible-holdout-result.json" href="{data_url(holdout)}">无改善对照</a>
      </div>
      <noscript><p class="note">当前不运行脚本，仅显示预算 12 的首个反例；下载仍可用。另一方案用 4、7 两只钟，首个重复是 5 与 9 Hz，指纹（1，2）。</p></noscript>
    </section>
  </section>
  <section class="below" aria-label="实验假设和复算">
    <details><summary>为什么共同周期大还会先撞？</summary><p>在第 n 个均匀采样时刻，频率 f 的同相余弦取 cos(2πfn/r)。加上采样率 r 的整数倍不变，变号也不变。r=7 时，6 和 −1 的余数等价，两者的余弦和 1 相同。不同采样钟可以各自因为不同理由折出相同值。</p><p>0–24 Hz 的碰撞对计数是所有指纹相同的不同频率组合；第一个重复决定可分前缀。两个目标不是一回事。最大 LCM 不是成熟精确方法的替身：这里的最长前缀方法就是按所选目标做完整穷举，没有比它更准的主张。</p></details>
    <details><summary>在终端复算这一张卡</summary><p id="work">{cap["work"]} 个签名单元；仅为预定义计量，不是运行时间。</p><pre><code id="probe-command">python -B -m eureka_sampling probe 24 5 7</code></pre><p>命令在解压目录中运行。完整计划与公开无改善对照可用 <code>lock → search → verify</code> 复算；允许修改范围和预算，但只能在计划声明的有限范围内下结论。</p></details>
    <p class="note">只针对同相（零初相）、整数频率、无噪声的均匀余弦采样。不恢复未知相位、非整数频率或真实仪器中的信号。</p>
  </section>
</main>
<footer class="foot-inner">Alias Counterexample Lab · 预先计算的离线合成实验 · 非实验室测量 · 不联网</footer>
<script type="application/json" id="observations">{safe_dump(result)}</script>
<script>{js}</script>
</body></html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new, external directory")
    parser.add_argument("--runtime", type=Path, default=BASE.parent, help=argparse.SUPPRESS)
    ns = parser.parse_args()
    output = ns.output.resolve()
    if (BASE.parent == output or BASE.parent in output.parents):
        parser.error("output must be outside the source tree")
    if not (ns.runtime / "eureka_sampling" / "__main__.py").is_file():
        parser.error("cannot find eureka_sampling in checkout")
    output.mkdir(exist_ok=False)
    result, develop, holdout, plan = model_output(output, ns.runtime.resolve())
    path = output / "index.html"
    path.write_text(render(result, develop, holdout, plan), encoding="utf-8", newline="\n")
    print(path)


if __name__ == "__main__":
    main()
