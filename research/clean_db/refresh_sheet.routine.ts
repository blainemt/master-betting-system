// Daily in-place refresh of the private "Betting Data" Google Sheet from /var/tmp/clean_db/sheets.
// Meant to run as a saved routine script after the 02:30 AM PT rebuild. Never shares or trashes anything.
import { read, writeFile } from "bot/box";
import { sheetsGetSpreadsheet, sheetsBatchUpdate } from "connectors/user-google-drive";

const ID = "1gHM66b-wEdgWJ5IB2FXFGoXApC0iiXfv87qViwOnNw4";
const DIR = "/var/tmp/clean_db/sheets";
const STATE = "/var/tmp/clean_db/sheet_sync_state.json";
const only: string[] = []; // empty = all tabs

async function text(p: string) { return (await read({ path: p, limit: 100000 })).content; }

const man = JSON.parse(await text(DIR + "/manifest.json"));
let last = "";
try { last = JSON.parse(await text(STATE)).built_at_pt; } catch {}
if (last === man.built_at_pt) {
  console.log("Sheet already has the " + last + " PT build.");
} else {
  const meta: any = await sheetsGetSpreadsheet({ spreadsheetId: ID, fields: ["sheets.properties"] });
  const props: Record<string, any> = {};
  for (const s of meta.sheets) props[s.properties.title] = s.properties;
  for (const t of man.tabs) {
    if (only.length && !only.includes(t.tab)) continue;
    const p = props[t.tab];
    if (!p) throw new Error("Missing tab " + t.tab);
    const sheetId = p.sheetId;
    const chunks: any[] = [];
    for (const f of t.files) chunks.push({ pasteData: { coordinate: { sheetId, rowIndex: f.row, columnIndex: 0 }, data: (await text(DIR + "/" + f.file)).replace(/\n$/, ""), type: "PASTE_VALUES", delimiter: "\t" } });
    const rows = Math.max(t.rows, 100);
    const reqs: any[] = [{ updateSheetProperties: { properties: { sheetId, gridProperties: { rowCount: rows, columnCount: t.cols } }, fields: "gridProperties(rowCount,columnCount)" } }];
    reqs.push({ updateCells: { range: { sheetId }, fields: "userEnteredValue" } });
    // first call clears and pastes atomically; later chunks follow
    const post: any[] = Object.entries(t.formats as Record<string, string[]>).map(([j, f]) => ({ repeatCell: { range: { sheetId, startRowIndex: 1, endRowIndex: rows, startColumnIndex: +j, endColumnIndex: +j + 1 }, cell: { userEnteredFormat: { numberFormat: { type: f[0], pattern: f[1] } } }, fields: "userEnteredFormat.numberFormat" } }));
    if (t.tab !== "Summary") post.push({ setBasicFilter: { filter: { range: { sheetId, startRowIndex: 0, endRowIndex: t.rows, startColumnIndex: 0, endColumnIndex: t.cols } } } });
    const n = chunks.length;
    await sheetsBatchUpdate({ spreadsheetId: ID, requests: [...reqs, chunks[0], ...(n === 1 ? post : [])] });
    for (let i = 1; i < n; i++) await sheetsBatchUpdate({ spreadsheetId: ID, requests: [chunks[i], ...(i === n - 1 ? post : [])] });
  }
  if (!only.length) await writeFile({ path: STATE, contents: JSON.stringify({ built_at_pt: man.built_at_pt, synced_at: new Date().toISOString() }) });
  console.log("Sheet refreshed to the " + man.built_at_pt + " PT build.");
}
