# 数据和工房

`vectors` 提供世界位移、本段扫掠和区间检查。`survey` 保存原物理读数，以页身份保留来源，按步号核对。`fold` 读取一致的 SQLite 快照，核对缺格、重叠和冲突，并提供整片摘要与原点闭弦行为。`permit` 把确认后的数值与物理范围封存在可移交文件中。

`fixture` 装载原料并显示剩余物理范围。`etch` 对工位命令判定执行和交件，回执与更新写在一个事务里。`workshop` 在分离的测量室与刻针室从公开操作演练日常流程。CLI 每次重开，两室只通过落地文件传递。

调查工具包括 `lineage`、`agreement`、`trace`、`extremes`。操作员可通过 `remaining-target`、`marks`、`sessions` 与 `check-ledger` 查看各工况下原有回执和物理进度。
