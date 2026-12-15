# TripWise — AI 旅行规划师

[English](README.md) · [Русский](README-RU.md) · [עברית](README-HE.md) · **简体中文**

TripWise 根据你对出行人、日期、预算和偏好的几个回答，生成完整旅行计划：目的地、航班、酒店、景点和每日行程。所有内容保存在本地电脑上，无需账户或云端。

## 主要功能

- **示例行程在「我的旅行」中：** 点击「加载 5 日示例」即可打开 5 天巴塞罗那与布拉瓦海岸示例行程。
- **检查与修改计划：** 检查问题、因下雨/航班延误/少走路/节省花费重新规划当天、撤销更改、优化路线顺序和预算。
- **旅途中：** 「今日」窗口显示当前停留点、航班状态（手动）、交通备注和出行估算——清楚标注 **估算** 或 **实时**。
- **离线：** 单个 HTML 文件的离线旅行包、无需网络的示意路线图、安装为应用以及点击刷新更新。
- **日历、预订与价格：** 导出 `.ics`、订阅链接、导入日历以及带确认步骤的 `.ics` 订阅连接；「向供应商预订」链接；连接供应商密钥后显示实时价格，否则诚实显示估算。
- **小组与账户（可选）：** 一次性验证码登录、邀请、角色、评论、投票、费用分摊和设备间同步。
- **语言与单位：** English、Русский、עברית（从右到左）、简体中文；公里/英里；10 种货币的离线参考汇率和可选刷新。
- **多城市：** 多城市、开口程和单程规划，检查日期并估算季节、人流与碳足迹；可直接从计划创建旅行草稿。
- **帮助与无障碍：** 四种语言的内置帮助中心、axe-core 无障碍检查、手机大按钮和键盘操作。

![中文界面 TripWise](docs/screenshots/locale-zh.png)

## 运行

需要 Python 3.11+，服务器默认运行在 `http://localhost:3025`。

```bash
uv sync
uv run uvicorn main:app --host 0.0.0.0 --port 3025
```

未配置供应商密钥时，应用使用估算数据和本地示例行程。

## 检查

```bash
uv run pytest -q
python scripts/eval_benchmark.py --baseline docs/EVAL-BASELINE.json
python scripts/release_check.py --browser
```

## 文档

- [中文帮助](docs/HELP-ZH.md)
- [部署](docs/DEPLOYMENT.md)
- [无障碍](docs/ACCESSIBILITY.md)
- [质量检查](docs/EVALS.md)
- [合作伙伴清单](docs/AFFILIATE-CHECKLIST.md)

完整英文说明和全部截图见 [README.md](README.md)。
