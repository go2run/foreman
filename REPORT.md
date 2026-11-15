# Agent 操作 Agent:終端機控制方案實測報告

日期:2026-11-12。所有結論都來自這個沙盒裡的實際執行,腳本在 `lab/drivers/`,原始輸出在 `lab/logs/`。

## 1. 結論

1. **「其他平台只能互動」這個前提已經不成立。** 我裝了五個 CLI 並讀它們實際的指令介面:Claude Code、Codex、Gemini、OpenCode、Antigravity 全部都有無頭模式,也全部有 ACP(Agent Client Protocol)路徑。Antigravity 是 `agy -p` 和 `agy acp`。
2. **最可靠的接法是結構化協定,不是讀畫面。** 透過 acpx(ACP 的無頭客戶端)呼叫時,完成、沒登入、拒絕授權、逾時、被殺,各有不同的結束碼和明確訊息,測試中沒有任何一次誤判。
3. **讀終端機畫面的編排工具(CAO、NTM)能用,但我抓到 6 次判讀錯誤或漏報。** 它們的價值在多 agent 協作、人可以進去看、自動重啟,代價是狀態是猜的。
4. **真的只能互動的 CLI 也有解。** 我做了一個假的互動專用 agent,用 tmux 讀畫面和 PTY 兩種驅動各跑 8 個情境,16 次全部判斷正確。關鍵是三樣東西:畫面狀態分類、輸出停滯計時、總時限。
5. **建議組合:** Claude Code 當呼叫方,用背景 shell 工作執行 `acpx <agent> exec`。被呼叫方結束時 Claude Code 會自動收到通知和結束碼。這條路徑我用 OpenCode 端到端跑通了。

## 2. 測試環境與限制

| 項目 | 內容 |
|---|---|
| 沙盒 | Linux x86_64,20 核心,31 GB,tmux 3.5a,Node 24.22.3,Python 3.14.10 |
| 被測 CLI | Claude Code 2.1.322、Codex 0.167.2、Gemini CLI 0.68.0、OpenCode 1.19.5、Antigravity CLI 1.5.7 |
| 被測工具 | acpx 0.22.0、CAO 2.5.4、NTM 1.38.0、tmux-mcp 0.2.2、PAL MCP(commit 7afc7c1) |
| 有登入的 | 只有 Claude。OpenCode 不用登入就能跑(用它的免費模型 big-pickle) |
| 沒登入的 | Codex、Gemini、Antigravity。這三個只測了介面和「沒登入時的行為」,成功路徑沒測 |

所以真正跑完整對話的被呼叫方是 Claude Code 和 OpenCode 兩個平台。

## 3. 各 CLI 的自動化介面(讀自安裝後的 `--help`)

| CLI | 無頭單次 | 結構化輸出 | 同一行程多回合 | ACP | 授權相關旗標 |
|---|---|---|---|---|---|
| Claude Code | `claude -p` | `--output-format json` 或 `stream-json` | `--input-format stream-json`、`--resume` | 轉接器 `claude-agent-acp` | `--permission-mode`、`--allowed-tools` |
| Codex | `codex exec` | `--json`、`-o 檔案` | `codex queue`、`codex resume` | 轉接器 `codex-acp` | `--approve-for-me`、`-s` |
| Gemini | `gemini -p` | `-o json` 或 `stream-json` | `--resume` | 原生 `gemini --acp` | `--approval-mode`、`--skip-trust` |
| OpenCode | `opencode run` | `--format json` | `--session`、`opencode serve` | 原生 `opencode acp` | `--auto` |
| Antigravity | `agy -p` | `--output-format json` 或 `stream-json` | `--input-format stream-json`、`--continue` | 原生 `agy acp` | `--mode`、`--sandbox`、`--print-timeout` |

`codex mcp-server` 在 0.167.2 的指令清單裡已經不存在。

## 4. 實測結果

### 4.1 沒登入時會不會卡住(`lab/logs/e1`)

| CLI | 無頭模式、沒有終端機 | 互動模式停在哪個畫面 |
|---|---|---|
| Gemini | 2 秒後結束碼 41,訊息清楚 | 「是否信任此資料夾」對話框 |
| Codex | 15 秒後結束碼 1(重連 5 次,401) | 登入選單 |
| Antigravity | **卡 60 秒**等 OAuth,之後結束碼 1。`--print-timeout 10s` 沒有縮短這段等待 | 登入方式選單 |
| OpenCode | 正常回答,結束碼 0,5 秒 | 直接就緒,沒有對話框 |
| Claude Code | (已登入) | 直接就緒 |

同樣是沒登入的 Antigravity,透過 ACP 呼叫時 **1 秒**就回報「找不到符合的登入憑證」(`lab/logs/e4`)。

### 4.2 無頭模式(Claude Code:`e2`,OpenCode:`e3`)

| 情境 | Claude Code `claude -p` | OpenCode `opencode run` |
|---|---|---|
| 正常完成 | 結束碼 0,4 秒,JSON 含結果、費用、session id | 結束碼 0,4 秒 |
| 工具需要授權但沒人批准 | 不會卡。結束碼 0,JSON 有 `permission_denials`,檔案沒被建立 | 不會卡,自動拒絕。**結束碼仍是 0,標準輸出是空的**,拒絕訊息只在 stderr |
| 給了自動批准旗標 | (沙盒預設就是略過授權) | `--auto`:結束碼 0,檔案建立 |
| 行程被 `kill -9` | 結束碼 137 | 結束碼 137 |
| 輪數上限 | 結束碼 1,`subtype: error_max_turns` | 未測 |
| 設定錯誤(模型名稱不存在) | 未測 | 結束碼 1,2 秒 |
| 接續先前對話 | `--resume` 成功 | (透過 acpx session 測,成功) |

兩個要注意的地方:

- **結束碼 0 不等於任務成功。** 授權被拒時兩者都回 0,要看輸出內容或 JSON 欄位。
- **`result` 事件不等於行程結束。** Claude Code 被要求跑 `sleep 90` 時,自己把它丟到背景並先送出 `result` 事件,但行程還活著。判斷結束要以行程退出為準。

### 4.3 acpx(`lab/logs/e4`)

| 情境 | 結果 |
|---|---|
| OpenCode 正常完成 | 結束碼 0,輸出結尾 `[done] end_turn`;JSON 模式有 `stopReason` |
| Claude Code(經轉接器) | 結束碼 0,21 秒(第一次含下載轉接器) |
| 沒登入:Gemini / Antigravity / Codex | 結束碼 1,分別 6 / 1 / 17 秒,訊息列出對方支援的登入方式 |
| `--deny-all` | 結束碼 **5**,檔案沒被建立 |
| 沒有終端機又需要詢問(`--non-interactive-permissions fail`) | 結束碼 **5** |
| `--approve-all` | 結束碼 0,檔案建立 |
| `--timeout 8`,任務會睡 60 秒 | 結束碼 **3**,12 秒返回 |
| 對話中把 agent 行程 `kill -9` | 立即返回,結束碼 1,訊息 `ACP agent disconnected during request (process_exit, signal=SIGKILL)` |
| 持久 session 兩回合 | 第二回合記得第一回合的內容 |

### 4.4 CAO(`lab/logs/e5`)

| 情境 | 結果 |
|---|---|
| `cao agent handoff` 給 Claude Code worker | 成功,16 秒,輸出乾淨 |
| `cao agent handoff` 給 OpenCode worker | 成功,16 秒,但輸出混進側欄文字:`Context … 12,216 tokensPONG … 6% used … $0.00 spent` |
| Claude Code supervisor 用 assign 派給 OpenCode worker | 成功,worker 的回覆自動送回 supervisor 收件匣,supervisor 回報 `WORKER_SAID=PONG` |
| worker 停在授權對話框 | 狀態正確顯示 `waiting_user_answer`,但 handoff 不會提早返回,等到 70 秒逾時才失敗 |
| worker 是沒登入的 Codex(停在登入選單) | 狀態 `waiting_user_answer`,handoff 等到 90 秒逾時 |
| worker 是沒登入的 Antigravity | **等了 365 秒**(我設的逾時是 100 秒),最後回 HTTP 500 |
| 只殺 worker 的 agent 行程(pane 還在) | 3 秒內狀態變 `error`,handoff 立即失敗返回 |
| 殺掉整個 pane | 狀態一直顯示 `processing`,handoff 等到 150 秒逾時 |
| worker 正在跑 `sleep 200` | 狀態顯示 `idle`(誤判) |

### 4.5 NTM(`lab/logs/e6`)

| 情境 | 結果 |
|---|---|
| 開 Claude Code + OpenCode 兩個 pane | 2 秒完成 |
| 對 Claude Code 送訊息並等完成 | 成功 |
| 對 OpenCode 送訊息 | 送達,OpenCode 2.6 秒就回答;但 NTM 判斷不出它的狀態(`UNKNOWN`),`wait` 等到 60 秒逾時 |
| 只殺 agent 行程 | 3 秒標成 error,12 秒內自動重啟。重啟後是全新對話,先前內容不在 |
| 殺掉整個 pane | 該 agent 直接從清單消失,50 秒內沒有重啟,也沒有紀錄 |
| Antigravity 停在登入選單 | 正確標成 `interactive_gate`,並說明「需要按鍵」 |
| Codex 停在登入選單 | 誤判成工作中(把 logo 當成轉圈動畫);但 `ntm send` 拒絕送出,理由是「提示會被對話框吃掉」 |

### 4.6 只能互動的假 agent(`lab/fixtures/mock_agent.py`,`lab/logs/e7`)

假 agent 的行為:拒絕非終端機輸入、開場信任對話框、轉圈動畫、中途授權詢問,並可依指令當掉、被殺、靜默卡死、無限忙碌。

| 驅動方式 | 結果 |
|---|---|
| 直接用管線 | 失敗,結束碼 2:「需要互動終端機」 |
| 假終端機 + 預先打好的輸入 | 正常路徑可以;遇到授權對話框時,下一行預打的輸入被當成答案,任務被拒;卡死時只能靠外層逾時 |
| tmux 讀畫面 + 狀態分類 | 8 個情境全對 |
| PTY(pexpect) | 8 個情境全對 |
| 只用 tmux hook、不讀畫面 | 分不出「閒置」「停在對話框」「卡死」,三者都只是靜默;只有行程結束能明確辨識 |

8 個情境:正常、授權後允許、授權後拒絕、對話框沒人回答、當掉(結束碼 3)、被殺(訊號 9)、靜默卡死、無限忙碌。

### 4.7 其他(`lab/logs/e8`、`e9`)

- **tmux-mcp:** 可用。等待工具單次最長 60 秒;遇到對話框或當機時只回 `matched: false` 加畫面內容,沒有結束碼,判斷全靠呼叫方的模型讀畫面。
- **PAL MCP 的 clink:** 預設安裝啟動即當掉(和新版 MCP SDK 不相容);釘住舊版後要求至少一組模型金鑰。繞過後委派給 Claude Code 成功(4.6 秒)。它是把無頭模式包成 MCP 工具,目前只設定了 claude、codex、gemini。
- **端到端:** 我用背景工作執行 `acpx … opencode exec`,要 OpenCode 建一個檔案。它完成後我自動收到通知和結束碼 0,檔案內容正確。
- **Claude Code 背景工作通知:** 這次過程中有 8 個背景工作結束,每一個都自動回報了結束碼(包含失敗的)。

### 4.8 回傳給呼叫方的資料量(同一個「回 PONG」任務)

| 方法 | 位元組 |
|---|---|
| `acpx --format quiet` | 3 |
| `opencode run` | 5 |
| `acpx`(文字) | 84 |
| `cao agent handoff --json`(Claude worker) | 241 |
| `cao agent handoff --json`(OpenCode worker) | 803 |
| `opencode run --format json` | 926 |
| 讀一次 Claude Code 畫面 | 1,247 |
| `claude -p --output-format json` | 1,961 |
| 讀一次 OpenCode 畫面 | 2,743 |
| `acpx --format json` | 3,726 |

讀畫面的做法每輪詢一次就付一次這個成本。

## 5. 各方案利弊

### 無頭模式直接呼叫
- 優點:零依賴;行程退出就是完成訊號;輸出乾淨。
- 缺點:每家旗標不同;中途不能互動;結束碼 0 不代表成功;Antigravity 沒登入時會卡 60 秒。
- 適合:單次委派、CI、背景工作。

### acpx(ACP)
- 優點:一套指令涵蓋 30 個 agent;授權請求變成協定訊息,可用政策自動回答;結束碼能區分逾時(3)、拒絕(5)、失敗(1);agent 被殺立即得知;有持久 session 和佇列;內附給 agent 讀的操作說明。
- 缺點:還沒到 1.0;需要 Node 22.13 以上;Claude 和 Codex 要靠轉接器,執行時用 `npx -y` 下載;人不能像 tmux 那樣進去看畫面。
- 適合:一個 agent 可靠地呼叫另一個平台的 agent。

### CAO
- 優點:完整的 supervisor 與 worker 模型;`cao agent handoff` 是專為 agent 設計的阻塞式指令;跨平台派工實測可行;會限制 supervisor 的工具;人可以 attach 進 tmux 看。
- 缺點:狀態靠讀畫面,實測誤判 3 次(工作中判成閒置、已死判成處理中、輸出混進介面文字);worker 停在對話框時不會提早通知;沒登入的 Antigravity 讓它卡 6 分鐘;對 Codex、Antigravity 無法強制工具限制(伺服器紀錄自己寫「視為不受限」)。
- 適合:需要多個 agent 互相傳訊的團隊式流程,而且有人會看。

### NTM
- 優點:自動重啟實測有效;對話框有兩層防護(標記互動關卡、拒絕把提示送進對話框);有大量給程式用的查詢旗標和 REST。
- 缺點:實測誤判或漏報 3 次(OpenCode 就緒與完成都判不出、Codex 登入畫面判成工作中、pane 消失時無聲移除);預設用略過授權的旗標啟動 agent;重啟不是接續,對話內容會遺失。
- 適合:長時間跑多個 Claude Code 或 Codex,由人監看。

### tmux-mcp
- 優點:最通用,任何終端機程式都能操作;人可以 attach。
- 缺點:沒有完成或當機訊號;每次等待最多 60 秒;每次都把畫面塞回模型的上下文。
- 適合:臨時操作沒有其他介面的程式。

### PAL clink
- 優點:在 Claude Code 裡變成一個工具呼叫。
- 缺點:目前裝不起來,要兩個繞道;預設用放寬授權的旗標;只支援三個 CLI。

### 自己寫 PTY 或 tmux 驅動
- 優點:實測最準(16/16),因為分類器是為那一個 CLI 寫的。
- 缺點:每個 CLI 要寫一個分類器,對方介面一改就要跟著改。
- 適合:真的沒有無頭模式也沒有 ACP 的 CLI。

## 6. 多個角度的評估

| 角度 | 判斷 |
|---|---|
| 可靠性 | 行程結束碼和協定的停止原因是事實,畫面判讀是推測。6 次誤判全部發生在讀畫面的工具上。 |
| 可維護性 | 讀畫面的工具和每個 CLI 的介面版本綁在一起(NTM 認不得 OpenCode 1.19.5)。協定綁的是有版本的規格。無頭模式綁的是各家旗標,共五種寫法。 |
| 安全 | NTM 和 PAL clink 預設用略過授權的旗標啟動子 agent。acpx 有明確的允許與拒絕政策。CAO 對 Claude 能強制工具限制,對 Codex 和 Antigravity 不能。子 agent 的輸出會進到呼叫方的上下文,讀畫面時連介面文字也會進去。 |
| 呼叫方 agent 的負擔 | 阻塞式指令加結束碼只要一次工具呼叫;輪詢畫面要很多次,而且每次都耗上下文。CAO 的 `--skill`、acpx 的 SKILL.md、NTM 的 `--robot-*` 都是特別為 agent 寫的介面。 |
| 人的監督 | tmux 類工具的優勢:worker 停在對話框時,人可以直接進去回答。協定類只有紀錄檔。 |
| 延遲 | 單次呼叫:`claude -p` 約 4 秒,`opencode run` 約 4 秒,acpx 約 6 到 13 秒,CAO handoff 約 16 秒。都是單次量測。 |
| 可攜性 | CAO、NTM、tmux-mcp 都依賴 tmux,Windows 原生沒有 tmux,通常要走 WSL 或像這個沙盒一樣的 Linux 環境(NTM 有發布 Windows 執行檔,我沒有測)。acpx 和無頭模式不需要 tmux。 |

## 7. 建議的接法

1. 被呼叫方有 ACP:用 `acpx <agent> exec`,加 `--timeout`,授權用 `--approve-reads` 或政策檔,放在背景工作執行。
2. 被呼叫方只有無頭模式:直接呼叫,外面包 `timeout`,要求 JSON 輸出,並檢查輸出內容而不只看結束碼。
3. 兩者都沒有:寫 PTY 驅動,包含狀態分類、停滯計時、總時限;送出前先確認畫面在輸入框(NTM 的做法)。
4. 需要多 agent 互相傳訊:用 CAO,另外自己加兩個檢查:輪詢 `cao agent status` 看是否為 `waiting_user_answer`,以及用 `tmux has-session` 確認 worker 還活著。
5. Antigravity:先登入一次,之後用 `acpx --agent "agy acp" exec …` 或 `agy -p --output-format json`,不要驅動它的互動畫面。

## 8. 沒有驗證的部分

- Codex、Gemini、Antigravity 登入後的成功路徑。需要你的帳號登入後才能測。
- 「agy 在標準輸出不是終端機時不輸出」這個第三方說法。
- 每個情境只跑一次,任務都很小;沒有壓力測試或長時間測試。
- NTM 的卡死偵測與帳號輪替、CAO 的網頁介面與 workflow、acpx 的 `--no-wait` 佇列與取消。
- Windows 原生環境。
- CAO 從外部對 Codex 設定檔做 handoff 時立即失敗,訊息是 `CAO_TERMINAL_ID not set`,原因我沒有查明;從 supervisor 內部呼叫則可以建立 worker。

## 9. 沙盒裡留下的東西

- 套件:`nodejs-24`、`npm`、`expect`、`jq`、`bsdextrautils`、`util-linux-extra`。
- npm 全域:`acpx`、`@openai/codex`、`@google/gemini-cli`、`opencode-ai`、`@gabrimatic/tmux-mcp`。
- 其他執行檔:`~/.local/bin/` 下的 `cao`(含三個相關指令)、`ntm`、`agy`;Python 環境 `~/labenv`。
- 設定與資料:`~/.config/ntm/`、`~/.aws/cli-agent-orchestrator/`、`~/.acpx/`、`~/lab-work/`。
- `agy` 安裝程式在 `~/.bashrc` 和 `~/.bash_profile` 各加了一行 PATH;我在 `/etc/sandbox-persistent.sh` 加了一行 PATH。
- 所有背景服務和 tmux 都已停止。`~/.claude/settings.json` 沒有改動。

## 10. 重現方式

```bash
cd lab
./drivers/e1_unauth.sh            # 沒登入時的行為
./drivers/e2_claude_headless.sh   # Claude Code 無頭模式
./drivers/e3_opencode_headless.sh # OpenCode 無頭模式
./drivers/e4_acpx.sh              # acpx
./drivers/e7_mock.sh              # 假 agent 與各種驅動
bash drivers/e5_cao_failures.sh   # CAO 失敗情境(需先啟動 cao-server)
bash drivers/e5_cao_kill.sh pane  # CAO:殺掉 worker(pane 或 agent)
```

NTM 的步驟是逐條手動執行的,輸出在 `lab/logs/e6/`。
