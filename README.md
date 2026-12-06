> [中文](README.zh-CN.md) | English

**Shared terminology:** Xinka = trusted knowledge atom (the smallest unit of trustworthy knowledge); 信卡 = Xinka card; 时间器官 = time organ; 星轴 = star-axis; 意识体 = consciousness core.

# Star-axis self-narrative engine xingzhou-narrative

**Star (future · direction) + axis (past · path) → self-narrative.** This engine mechanically turns a person's star-axis into a story about “who I am.” No neural network: it uses tables, rules, and templates, with zero model calls. When it cannot find something, it records “not collected”; it does not invent it.

> Star-axis self-narrative: a system's account of itself. The axis is the path it has traveled; the star is the direction it wants to go.
> Carrying the path toward the direction is a complete self.
> The axis is what I did and how I got here (past · path); the star is what I will do and where I am going (future · direction).
> Together, star-axis means where I came from + where I am going—a conversation between the past and future.

## Usage (two levels)

Positioning: a toy-level socket with professional-grade uses. This line is a narrative generator (the toy level provides the foundation); it does not implement an understanding mechanism. In a think-tank scenario it becomes a construction channel and a serious productivity tool (see `docs/mcp.md`). Usage is consolidated into two levels: **toy level = plot inference** (for play: character inference and story generation); **professional level = the Sage Hall think tank** (serious productivity, the largest use of this line: establish stars and axes for historical sages and invite them in as advisors). Three earlier uses are merged into these two levels: “movie material perpetual motion machine” belongs to toy-level plot inference; “private think tank” and “Sage Hall” belong to the professional Sage Hall think tank.

Compared with the Xinka library (two lines at two scales, each staying in its own place): the star-axis line is a toy-level narrative generator, while the Xinka library is a feature-level memory system. Star-axis is self-narrative and settles passively (the account settles as life is lived); the Xinka library is not self-narrative and settles actively (features are intentionally collected to accumulate understanding).

1. **Plot inference**〔toy level: play/creation/exhibit〕 — establish a star and axis for a character, then perform character inference and story generation: the same character with a different axis becomes the backstory of a new film.
   > Small steps: write two files in the format under `samples/` (`star.json` for the star and `axis.jsonl` for the axis) → `cd src && python3 -m xzntv gen-bio --star your-star.json --axis your-axis.jsonl` → the growth narrative, self-narrative ledger, and self-card group are written to disk → change, extend, or replace the star and run it again for another pass.
2. **Sage Hall think tank**〔professional level: serious productivity; the largest use of this line〕 — establish stars and axes for historical sages and invite them in as advisors. Starting with public-domain figures is safest (for example, the Sun Wukong sample from *Journey to the West*). Collect a sage's words and deeds into an axis and establish aspirations as a star; ask whenever needed. Each advisor = one star file + one axis, with memory, position, and path. When asking for advice, consult each account and see whose words hold up.
   For example, in a “Zhen Guan court,” invite famous ministers into your think tank: each has a star, axis, and position. Wei Zheng dares to remonstrate, Fang Xuanling is good at planning, and Du Ruhui can decide; asking everyone around an issue is an imperial-court meeting.

## Engine (CLI + WASM)

| Command | Output |
|---|---|
| `python3 -m xzntv gen-journal --star S.json --axis A.jsonl` | Self-narrative ledger (five daily sections: did/learned/chosen/missed/change tomorrow) |
| `python3 -m xzntv gen-bio --star S.json --axis A.jsonl` | Growth narrative (star-axis read together: arc + closure determination) |
| `python3 -m xzntv cards --star S.json --axis A.jsonl` | Self-card group (Xinka card schema v1.0.0, tag-level credential anchors) |
| `python3 -m xzntv validate / star-check` | Axis-file validation / star check (the reason field quotes the original star text) |

The WASM version (`src/wasm/`, zero dependencies) and the CLI are **byte-level identical at the core**: same input and machine clock → byte-for-byte identical output (parity measured 5/5 samples with diff=0). Interfaces and differences are in `docs/api.md`.

## Sample package (download and play; see `samples/README.md`)

| Sample | Nature |
|---|---|
| 01-Mitsui Hisashi (with character card and scenario play file) | Tribute/research use · fictional fan interpretation, unrelated to real works or people |
| 02-Naruto Uzumaki / 03-Monkey D. Luffy / 04-Tanjirou Kamado | Tribute/research use · same as above |
| 05-Sun Wukong · *Journey to the West* | Public domain (classical literature) · research use |

Each sample contains a star file, axis file, and three real engine runs (self-narrative ledger, growth narrative, and self-card group) plus a validation report. Three ways to play: **read the axis** (one line per event with credentials) → **see the self as cards** (tag-level credential anchors) → **read the growth narrative** (how the star was pulled off course and back).

## Documentation

- `docs/schema.md` — star/axis/output schemas (including source discipline for the 24 solar-term table)
- `docs/api.md` — CLI/WASM interfaces, error codes, and version differences
- `docs/mcp.md` — MCP socket (stdio standard interface, five ports; plain-language and formal versions, including the installation order)
- `docs/压测指引.md` / `docs/压测报告-三向.md` — rerun instructions and measured data

## Three-way stress test (measured records in the delivery package; original totals cannot be rechecked in the repository)

Evidence boundary: the following historical totals and per-case original records accompany the delivery package and are not in this repository; **the repository cannot recheck** those historical receipts. What can be rerun in the repository is the current `tests/` and `tools/` test surface; those cannot be used to falsely claim reproduction of the delivery-package history.

- (1) Multi-user concurrent downloads + sample runs: the delivery-package record says **20/20 users passed and output fingerprints matched for everyone**
- (2) Long-axis performance: a 100,000-line axis completed the full chain in **<0.7s** (gen-journal 0.08s / gen-bio 0.18s / cards 0.02s)
- (3) Malicious-input fault tolerance: the delivery-package record says **32/32 passed** (no crash / coded exit / time limit)
- Repository-rerunnable gates: unit + invariant 33/33, MCP socket test 28/28, WASM↔CLI parity 10/10

## License

AGPL-3.0-or-later (`LICENSE`, GNU official text). The anime samples are fictional interpretations paying tribute to their original works, for learning and research only, not for commercial use; the original rights remain with their owners (`NOTICE` / `COPYRIGHT.md`). The open-source parts are the method and samples; all samples are fictional interpretations and must not be presented as real people or events.

Repository: github.com/renshiliao/xingzhou-narrative ｜ Open-source topic on the website: https://xinka.ai/xinka-opensource.html

---

**Do not reproduce consciousness samples of dangerous people. Reproduction is the user's freedom, and the user bears all responsibility.**
