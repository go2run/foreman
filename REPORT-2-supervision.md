# 監督者引導執行中的子代理:實測報告

日期:2026-11-12。接續 `REPORT.md`。情境:強模型(例如 Fable 5.2)當監督者,便宜模型或其他平台的 agent(Haiku 5.5、Codex、Antigravity `agy`)當子代理;子代理邊做邊回報,監督者在它還在跑的時候修正方向,目的是省流量。

腳本在 `lab/drivers/`,原始輸出在 `lab/logs/e10` 到 `e16`。

## 1. 結論

1. **「執行中引導」的機制已經存在,而且實測有效**,Codex 和 Claude 都有。四條路徑都在子代理跑到第 3 步時插話,子代理都沒有繼續做第 4、5 步。
2. **沒有一個現成指令把這件事包好給三家用。** acpx、CAO、OpenAI 的 codex-plugin-cc 都只有「查狀態、取消、排隊」,沒有執行中引導。目前能用的是協定本身,加上一支很短的橋接腳本(本次的 `acp_steer.py` 就是原型)。
3. **Antigravity 可以引導,但只能走 ACP,而且方法和另外兩家不同。** 登入後用真模型實測:`_session/steering` 不支援;執行中再送一次 `session/prompt` 有效(做完第 3 步就停);`agy -p` 的 stdin 串流只會排隊,5 步全做完才處理。
4. **真正的瓶頸是監督者的反應時間,不是送達速度。** 訊息送出後 2 到 3 秒就生效;但我(Fable)從收到進度通知到送出引導花了 29 秒,Haiku 在這段時間多跑了 2 個階段。
5. **要保證「不做錯事」,用階段關卡比事後插話可靠。** 子代理每個階段開始前先送出計畫並等回覆。實測 Haiku 三個關卡全部照辦,零個多餘動作。
6. **`--advisor`(便宜模型主動問強模型)可用但單次很貴**:一次諮詢讓 Opus 讀了 40,959 個輸入 token。

## 2. 執行中引導:實測結果

同一個任務:依序跑 5 個各 3 到 4 秒的指令。監督者在第 2 個完成後約 1 秒送出「改變計畫,立刻回報」。

| 子代理 | 通道 | 引導方法 | 結果 |
|---|---|---|---|
| Codex 0.167.2 | `codex app-server` | `turn/steer` | 立即接受。執行中的指令沒被砍,2.1 秒後跑完,引導訊息進入下一次模型請求,任務在第 3 步結束 |
| Codex | `codex app-server` | `turn/interrupt` | 0.03 秒內回合結束,狀態 `interrupted` |
| Codex | `codex-acp` 1.13.1 | `_session/steering` | 回 `{"outcome":"injected"}`,第 3 步後結束 |
| Claude (Haiku) | `claude -p` 串流輸入 | 對 stdin 再寫一則 user 訊息 | 第 3 步的結果回來後同一回合內收到,回 `PIVOT 3` |
| Claude (Haiku) | `claude-agent-acp` 0.95.0 | `_session/steering` | 回 `injected`。它會搶先:把執行中的指令丟到背景就回答(先答 `PIVOT 2`,6 秒後自己更正為 3) |
| Claude (Haiku) | Claude Code 原生子代理 | `SendMessage` | 送出 2 秒後子代理執行了新指令;第 5、6 階段沒有開始 |
| OpenCode 1.19.5 | `opencode acp` | `_session/steering` | 不支援(`-32601 Method not found`),5 步全部跑完 |
| OpenCode | `opencode acp` | 執行中再送一次 `session/prompt` | 被接受,下一步之後生效,回 `PIVOT 3` |
| OpenCode | `opencode acp` | `session/cancel` 再送新提示 | 立即 `cancelled`;同一個 session 保留上下文,1.7 秒回答 |
| Antigravity 1.5.7 | `agy acp` | `_session/steering` | 不支援(`-32601 Method not found`),5 步全部跑完 |
| Antigravity | `agy acp` | 執行中再送一次 `session/prompt` | 有效。第一個請求立刻以 `end_turn` 返回,進行中的第 3 步做完後引導生效,回 `PIVOT 3` |
| Antigravity | `agy acp` | `session/cancel` 再送新提示 | 立即 `cancelled`;同一個 session 1.7 秒回 `PIVOT 2` |
| Antigravity | `agy -p` 串流輸入 | 對 stdin 再寫一則 user 訊息 | **無效,只排隊。** 5 步全做完、第一回合結束後才處理,回 `PIVOT 5` |

Antigravity 這幾列是登入後用真模型(Gemini 3.8 Flash Low)跑的,記錄在 `lab/logs/e17`。另外兩點:

- `agy acp` 每個 shell 指令都會先送 `session/request_permission` 給客戶端。這等於內建的逐指令關卡,監督者可以在指令執行前拒絕。
- `agy` 的串流格式和 Claude 不同:輸入是 `{"event":"user","message":{"content":"…"}}`,輸出是 `init`、`step_update`、`result`。它不接受中斷訊息,只能用 SIGINT。

錯誤處理也測了:`turn/steer` 的 `expectedTurnId` 不符會被拒絕且工作照常繼續;沒有回合在跑時回 `no active turn to steer`。

Codex 沒登入,所以這些是用假的模型端點(`lab/fixtures/mock_responses.py`)跑的:Codex 本體、app-server、轉接器都是真的,只有「模型」是腳本。它證明的是引導訊息確實進了下一次模型請求;真模型會不會聽話沒有測到。

握手時宣告的 steering 支援:

| Agent | `_meta.steering.supported` |
|---|---|
| claude-agent-acp 0.95.0 | 有 |
| codex-acp 1.13.1 | 有 |
| Antigravity `agy acp` 1.5.7 | 沒有 |
| OpenCode 1.19.5 | 沒有 |
| Gemini CLI 0.68.0 | 沒有 |

`_session/steering` 是廠商擴充,不在 ACP 正式規格裡;標準化提案(`session/inject`)還在討論。

## 3. 進度回報

每條通道都會逐步送出事件,不需要子代理配合:

| 通道 | 事件 |
|---|---|
| `codex exec --json` | `item.started` / `item.completed`(指令、訊息)、`turn.completed` |
| `codex app-server` | `item/started`、`item/completed`、`turn/plan/updated`、`thread/status/changed` |
| `claude -p --output-format stream-json` | 每個工具呼叫與結果 |
| ACP | `session/update`(`tool_call`、`tool_call_update`、`plan`、訊息片段) |
| Claude Code 原生子代理 | **沒有**逐步事件,監督者只在結束時收到通知。這次是讓子代理把階段寫進檔案,再用背景工作監看 |

原始事件流很大,不能直接給監督者讀:

| 任務 | 原始事件流 | 摘要後 |
|---|---|---|
| 5 步(Claude 串流) | 32,361 位元組 | 約 1 KB |
| 5 步(Claude 經 ACP) | 58,716 位元組 | 約 1 KB |
| 5 步(Codex 經 ACP) | 18,723 位元組 | 約 1 KB |
| 3 關卡的查找任務 | 55,821 位元組 | 3 則各約 300 字元的計畫 |

## 4. 監督者延遲與階段關卡

**事後插話(e14)。** Haiku 子代理跑 6 個各 10 秒的階段。時間軸:

| 時間 | 事件 |
|---|---|
| 06:17:34 | 子代理開始第 2 階段,監督者被通知 |
| 06:18:03 | 監督者送出引導(延遲 29 秒;當時我正在做另一個網頁查詢) |
| 06:18:05 | 子代理執行引導的指令 |
| | 第 3、4 階段已經開始了;第 5、6 階段沒有開始 |

**階段關卡(e16)。** 子代理每個階段前執行 `gate.sh "<階段>:<我要做什麼>"`,這個指令會卡住直到監督者回覆。它只是一個 shell 指令,所以任何平台的 agent 都能用。這次的監督者是固定回覆的腳本,延遲 3 秒。

| 關卡 | Haiku 的計畫 | 監督者回覆 | Haiku 實際做的 |
|---|---|---|---|
| 1 計畫 | 對整個 `lab/` 做 grep | 同意 | (沒有動作) |
| 2 查找 | `grep -rn` 整個 `lab/`,再讀符合的檔案 | 改:只讀 `codex_appserver_steer.py` | 只讀了那一個檔案,沒有 grep |
| 3 寫答案 | 用英文寫一段 | 改:用繁體中文,並寫出前置條件參數 | 繁體中文,有寫 `expectedTurnId` |

Haiku 這一趟花費 $0.0095。

**真的由模型當監督者的階段關卡(e18)。** 子代理是 `agy`(Gemini 3.8 Flash Low,真模型),監督者是 Fable,看了每一關的計畫才決定。任務:查出 `gate.sh` 怎麼判斷等太久、之後怎麼做。

| 關卡 | agy 的計畫 | Fable 的決定 | 回覆延遲 | agy 實際做的 |
|---|---|---|---|---|
| 1 計畫 | 檢查 `drivers/gate.sh` 和相關檔案 | 同意 | 3 秒 | (沒有動作) |
| 2 查找 | 讀 `gate.sh`,並「搜尋」逾時處理 | 改:只讀那一個檔案,不准搜尋 | 6 秒 | 只讀了 `gate.sh` |
| 3 寫答案 | 英文說明迴圈次數、訊息、結束碼 | 改:繁體中文、最多三句、補上預設等待秒數 | 5 秒 | 繁體中文三句,寫出 120 秒 |

從第一關到結束 30 秒,答案和原始碼一致。agy 多做了一個沒被要求的動作:寫完後把答案檔讀回來一次。子代理用了 65,382 個 token;原始事件流 10,665 位元組,監督者只讀了三則計畫。

這次回覆延遲是 3 到 6 秒,前面事後插話那次是 29 秒。差別在於這次監督者只在等關卡,那次正在做別的查詢。

## 5. 成本數據

| 項目 | 量測值 |
|---|---|
| Haiku 跑 5 步任務 | $0.0073 |
| Haiku 跑 3 關卡查找任務 | $0.0095 |
| 原生 Haiku 子代理(5 次工具呼叫) | 約 51,000 token |
| `--advisor opus` 諮詢一次 | Opus 輸入 40,959 token、輸出 502,$0.174;同一回合 Haiku 部分 $0.0067 |

`--advisor` 每次諮詢都讓強模型重讀子代理的整份上下文,而且這次沒有命中快取,所以只適合偶爾問一次。

推論(沒有量測):監督者每被喚醒一次,就要重讀自己的整份上下文。所以喚醒次數比每次讀多少字更影響成本;關卡設在階段邊界,不要設在每個工具呼叫。

## 6. 現成工具盤點

實際跑過的:

| 工具 | 進度 | 執行中引導 | 備註 |
|---|---|---|---|
| Codex app-server | 有 | 有(`turn/steer`) | 官方。Codex 專用 |
| claude-agent-acp、codex-acp | 有 | 有(`_session/steering`) | 兩家用同一個介面 |
| Claude Code `SendMessage` | 只有結束通知 | 有 | 只能管 Claude 子代理 |
| Claude Code `--advisor` | 不適用 | 子代理主動問 | 說明文字沒列出這個旗標 |
| acpx 0.22.0 | 有(`--format json`) | 沒有 | 只有 `cancel` 和排隊;自己的說明寫明不支援 |
| CAO 2.5.4 | 讀畫面 | 沒有 | 自己的文件寫:訊息只在對方閒置或完成時送達 |
| OpenCode ACP | 有 | 再送一次提示即可 | 見第 2 節 |

只讀過文件、沒有安裝測試的:

| 工具 | 文件上的說法 |
|---|---|
| OpenAI codex-plugin-cc | Claude Code 裡委派給 Codex,有 `/codex:status`、`/codex:result`、`/codex:cancel`;沒有找到引導指令 |
| Coral | 單一執行檔,包裝 Claude Code、Codex、`agy`、Pi、OpenCode,有 orchestrator 和看板;訊息如何送到忙碌中的 worker,文件沒寫 |
| Orkestra、Orc Boss | 多 agent 編排,有 director 或 manager 角色;沒有找到執行中引導的說明 |
| Block buzz | 把訊息路由給 goose、claude-code、codex,用的就是 `_session/steering` |

## 7. 建議接法

1. **Fable 監督 Haiku,都在 Claude Code 裡:** 用原生子代理並指定 `model: haiku`,任務裡規定階段關卡;需要臨時修正時用 `SendMessage`。
2. **Claude 監督 Codex:** `codex app-server` 加 `turn/steer`,或 `codex-acp` 加 `_session/steering`。後者和 Claude 子代理共用同一支橋接腳本。
3. **監督 Antigravity:** 用 `agy acp`,不要用 `agy -p` 的串流輸入。引導用「執行中再送一次 `session/prompt`」,要硬停用 `session/cancel`;也可以利用它逐指令的授權請求當關卡。
4. **Codex 當監督者:** 上面的方法都是指令列程式,Codex 可以用 shell 執行同樣的腳本。這一項沒有測到。
5. **不管哪一種:** 監督者只讀摘要,不讀原始事件流;關卡放在計畫、搜尋條件、產出這三個點。

## 8. 沒有驗證的部分

- Codex 用真模型時是否聽從引導(這次是假模型)。
- Codex 或 Antigravity 當監督者。
- Antigravity 只用 Gemini 3.8 Flash Low 測過,每種做法一到兩次;它的 Gemini API key 登入方式沒有確認(設假的 `GEMINI_API_KEY` 時 `agy -p` 仍要求 Google 登入)。
- 每種情境只跑一次,任務都很小。
- Coral、Orkestra、codex-plugin-cc 沒有安裝。
- 用假模型跑 codex-acp 時,回合結束後多出 6 個沒有提示內容的模型請求,用途沒有查明。
- Claude Code 串流輸入的 `interrupt` 控制訊息沒有測。

## 9. 重現方式

```bash
cd lab
# Codex:假模型 + app-server 引導(steer | interrupt | wrong_id | idle_steer | none)
./drivers/mock_up.sh logs/e11/mock.jsonl 5 3
CODEX_HOME=~/lab-work/codex-mock NO_PROXY=127.0.0.1 python3 drivers/codex_appserver_steer.py steer 2

# Claude(Haiku):對 stdin 寫第二則訊息
python3 drivers/stream_steer.py 2 steer -- claude -p --model haiku \
  --input-format stream-json --output-format stream-json --verbose --replay-user-messages

# ACP:init | steer | cancel | prompt2
ACP_MODEL=haiku python3 drivers/acp_steer.py steer 2 -- node <claude-agent-acp 的 dist/index.js>
python3 drivers/acp_steer.py prompt2 2 -- opencode acp

# Antigravity(需已登入):ACP 三種做法,以及 stdin 串流
ACP_MODEL=gemini-3.8-flash-low python3 drivers/acp_steer.py prompt2 2 -- agy acp
python3 drivers/agy_stream_steer.py steer 2

# 階段關卡:子代理端是 drivers/gate.sh,固定回覆的監督者是 fixtures/gate_supervisor_scripted.sh
```

注意:`codex exec` 在標準輸入不是終端機時會等輸入,要加 `</dev/null`。`claude-agent-acp` 預設模型是 Fable,要用 `session/set_config_option` 改成 `haiku`。

`agy` 的 `-p` 一定要帶值,串流輸入時寫成 `-p=`;`--mode auto` 在這個帳號不可用,無頭測試用的是 `--dangerously-skip-permissions`。

沙盒裡現在存有 Antigravity 的 Google 登入憑證(授權範圍含 `cloud-platform`);登入時「同意收集互動資料」的選項已取消勾選。

本次新增的沙盒狀態:`~/lab-work/codex-mock`(假模型用的 Codex 設定,沒有動到 `~/.codex`)、`~/lab-work/e11` 到 `e16`。背景行程都已停止。
