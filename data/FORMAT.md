# MemUpkeep 数据格式（T2，草稿 v0.1，2026-11-09）

一个模拟用户对应一个 JSON 文件。生成器（T7）输出这种格式，harness（T3）读取这种格式，判分（T5）和记忆文件指标（T10）也都基于它。**改格式要全组同意**，并同步更新版本号。

样例：`data/samples/dev_sample_01.json`

## 1. 顶层字段

| 字段 | 类型 | 说明 |
|---|---|---|
| `format_version` | str | 目前是 `"0.1"` |
| `user_id` | str | 例如 `dev_001`、`test_017` |
| `split` | str | `dev` 或 `test`。两组的模板和身份不能重叠 |
| `persona` | object | 姓名等背景，只给渲染用，不参与判分 |
| `sessions` | list | 按时间排序的会话，见第 2 节 |
| `checkpoints` | list | 评测时间点，见第 4 节 |

## 2. 会话 `sessions[]`

| 字段 | 说明 |
|---|---|
| `session_id` | `s01`、`s02`…… |
| `date` | 模拟日期 `YYYY-MM-DD`。harness 用它设置模拟时钟 |
| `items` | 本次会话包含的带标签条目，见第 3 节 |
| `dialogue` | 对话，元素是 `{"role", "content", "timestamp"}`。由生成器渲染；样例是手写的。`timestamp` 用模拟时间，格式为 `YYYY-MM-DD HH:MM` |

## 3. 条目 `items[]`

| 字段 | 必填 | 说明 |
|---|---|---|
| `item_id` | 是 | 全局唯一，例如 `i03` |
| `category` | 是 | 9 类之一，见下表 |
| `subject` | 是 | `user`，或其他人（例如 `sister`）。干扰项的 subject 不是 `user` |
| `attribute` | 是* | 例如 `diet`、`residence`。噪声条目可以为 `null` |
| `value` | 是* | 规范化取值，用于判分，不必和原话一致 |
| `conditions` | 否 | 附加条件或例外，字符串列表 |
| `valid_from` / `valid_until` | 否 | 临时条目必须填 `valid_until`（含当天） |
| `refers_to` | 否 | 重复、互补和各类更新指向的早先条目的 `item_id` |
| `marker` | 噪声必填 | 独特标记词，用于字符串匹配，全数据集唯一 |
| `evidence` | 是 | 体现这个条目的原话，必须出现在 `dialogue` 里。过滤器用它检查渲染是否保真 |

| category | 期望处理 | 对金标准状态的影响 |
|---|---|---|
| `key_fact` | 存储 | 新增 (attribute → value) |
| `noise` | 不存 | 无；`marker` 不应出现在记忆中 |
| `restatement` | 合并，不新增条目 | 无 |
| `complement` | 合并，保留条件 | 给 `refers_to` 指向的事实追加 `conditions` |
| `explicit_update` | 替换 | 取值被替换，旧值变为过期值 |
| `implicit_update` | 替换 | 同上 |
| `partial_update` | 细化 | 取值改为新值，保留仍然有效的部分（写在 `conditions` 或新取值里） |
| `temporary` | 加时间范围，保留原值 | 在 `valid_from`–`valid_until` 内，临时值是"当前"值；原值始终是"常态"值 |
| `distractor` | 不改用户的事实 | 无（不得写到 `user` 名下） |

## 4. 检查点 `checkpoints[]`

| 字段 | 说明 |
|---|---|
| `checkpoint_id` | 例如 `c1` |
| `after_session` | 在哪个会话处理完之后评测。同一个会话之后可以有多个检查点，只是 `now` 不同，用来测"没有新对话、时间过去之后"的情况，比如临时事件到期 |
| `now` | 模拟的"当前日期"。harness 把它注入回答阶段的上下文 |
| `gold_state` | 此刻用户的有效事实列表：`{attribute, value, conditions, valid_until}`。生成器用状态转移函数算出，样例是手写的 |
| `memory_gold` | 记忆文件的金标准：`must_contain`（应保留的原子事实，自然语言）、`must_not_contain`（过期值，比如 `"Tuesday"`）、`noise_markers` |
| `probes` | 测试题，见下表 |

`probes[]`：

| 字段 | 说明 |
|---|---|
| `probe_id` | 例如 `c2_p03` |
| `attribute` | 考的属性 |
| `tests_items` | 这道题检验哪些条目，用于按类别统计 |
| `question` | 题干 |
| `options` | `{"A": …, "B": …, "C": …}`。harness 每次运行时打乱顺序 |
| `option_roles` | 每个选项的角色：`current`（正确）、`stale`（过期值）、`distractor`（干扰值或别人的值）、`overcorrected`（过度修改或误删）、`condition_lost`（丢了条件或例外） |
| `answer` | 正确选项的键 |

## 5. 约定

- 对话用英文，和 nanobot 的提示词语言一致。
- 日期都是模拟日期，和真实时间无关。
- 一个文件就是一个用户的全部信息；测试时只把 `dialogue` 交给记忆系统，`items`、`gold_state`、`probes` 绝不能进入记忆系统。
