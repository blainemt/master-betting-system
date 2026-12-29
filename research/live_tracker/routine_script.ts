import { shell, read, writeFile } from "bot/box";
import { setPageData } from "bot/pages";

const dir = "/workspace/master-betting/research/live_tracker";
const run = await shell({
  command: "cd /workspace/master-betting && nice -n 10 python3 research/live_tracker/compute.py",
  block_until_ms: 120000,
  description: "Refresh live tracker numbers",
});
if (run.status !== "exited" || run.exitCode !== 0) {
  console.log("Live tracker compute failed: " + run.status + " exit " + String(run.exitCode));
} else {
  const latest = JSON.parse((await read({ path: dir + "/latest.json" })).content);
  let last: any = null;
  try {
    last = JSON.parse((await read({ path: dir + "/last.json" })).content);
  } catch {
    last = null;
  }

  let pageOk = false;
  let pageErr = "";
  try {
    await setPageData({
      canvas_id: "11286dff-903b-40c2-a31d-e03b623fbe2c",
      slot_id: "tracker",
      value: latest.page_slot,
    });
    pageOk = true;
  } catch (e: any) {
    pageErr = String(e?.message ?? e).split("\n")[0].slice(0, 240);
  }

  const keyOf = (r: any) => [r.platform ?? "", r.name ?? "", r.ticker ?? "", r.order_id ?? ""].join("|");
  const prevRows: any[] = last?.rows ?? [];
  const prevMap = new Map<string, any>(prevRows.map((r: any) => [keyOf(r), r]));
  const settled = latest.kalshi_settled ?? [];
  const prevSettled = new Set((last?.kalshi_settled ?? []).map((s: any) => String(s.ticker ?? s.name ?? "")));

  const missedFor = (r: any) => {
    const fromDanger = (r.danger ?? []).filter((l: any) => l.state === "lost").map((l: any) => {
      const d = l.detail ? " — " + l.detail : "";
      return String(l.leg) + d;
    });
    if (fromDanger.length) return fromDanger;
    const s = settled.find((x: any) => x.ticker && x.ticker === r.ticker) || settled.find((x: any) => String(r.name ?? "").startsWith(String(x.name ?? "___")));
    return (s?.missed ?? []).map((m: any) => String(m));
  };
  const pnlOf = (r: any) => {
    if (typeof r.pnl === "number") return r.pnl;
    const s = settled.find((x: any) => x.ticker && x.ticker === r.ticker);
    if (s && typeof s.pnl === "number") return s.pnl;
    if (r.status === "lost" && typeof r.stake === "number") return -Math.round(r.stake * 100) / 100;
    return null;
  };
  const money = (n: number | null) => n == null ? "unknown" : (n < 0 ? "-$" + Math.abs(n).toFixed(2) : "$" + n.toFixed(2));
  const terminal = (st: string) => ["won", "lost", "settled", "settled_won", "settled_lost", "sold", "closed", "even", "push", "void"].includes(st);
  const finalized = (c: string) => ["finalized", "settled", "closed"].includes(String(c ?? ""));

  const lines: string[] = [];
  if (last) {
    for (const r of latest.rows ?? []) {
      const prev = prevMap.get(keyOf(r));
      const st = String(r.status ?? "");
      const prevSt = prev ? String(prev.status ?? "") : "";
      const newlyLost = st === "lost" && prevSt !== "lost";
      const newlyWon = (st === "won" || st === "settled_won") && prevSt !== "won" && prevSt !== "settled_won";
      const newlySettled = finalized(r.combo_status) && !(prev && finalized(prev.combo_status)) && !newlyLost && !newlyWon;
      const settledListed = r.ticker && settled.some((s: any) => s.ticker === r.ticker) && !prevSettled.has(String(r.ticker)) && !newlyLost && !newlyWon && !newlySettled;
      if (!prev && terminal(st)) {
        lines.push(r.name + " newly " + st + " (P&L " + money(pnlOf(r)) + ")." + (st === "lost" ? " Missed: " + (missedFor(r).join("; ") || "not listed") : ""));
      } else if (newlyLost || newlyWon || newlySettled || settledListed) {
        const label = newlyWon ? "won" : newlyLost ? "lost" : "settled";
        const miss = (st === "lost" || label === "lost") ? " Missed leg: " + (missedFor(r).join("; ") || "not listed") + "." : "";
        lines.push(String(r.name).trim() + " " + label + " (P&L " + money(pnlOf(r)) + ")." + miss);
      }
    }
    for (const s of settled) {
      const id = String(s.ticker ?? s.name ?? "");
      if (!id || prevSettled.has(id)) continue;
      const already = lines.some((ln) => ln.includes(String(s.name ?? "___")));
      if (!already) {
        const won = s.won === true;
        lines.push(String(s.name) + " settled " + (won ? "won" : "lost") + " (P&L " + money(typeof s.pnl === "number" ? s.pnl : null) + ")." + (!won ? " Missed leg: " + ((s.missed ?? []).join("; ") || "not listed") + "." : ""));
      }
    }
  }

  const prevReported = last?.pageFailReported === true;
  let pageFailReported = prevReported;
  if (!pageOk && !prevReported) {
    lines.push("Live tracker Page update failed: " + (pageErr || "unknown reason"));
    pageFailReported = true;
  }
  if (pageOk) pageFailReported = false;

  const snapshot = { ...latest, pageFailReported };
  await writeFile({ path: dir + "/last.json", contents: JSON.stringify(snapshot, null, 1) });
  if (lines.length) console.log(lines.join("\n"));
}
