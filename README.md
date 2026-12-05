# 玻璃拉管退火台（32-glassdraw）

**所属领域**：应用开发 · **子方向**：全栈

退火台业务覆盖炉温开次向导、退火曲线段控、测厚联检、出窑合格章与窑位占用。前端为左侧导航 + 多步表单向导（淡钢蓝主题），后端按 `furnace` / `anneal` / `gauges` / `shipping` 子包划分 API。

## 一键起环境

```bash
docker compose up -d --build
```

浏览器访问：<http://localhost:13411>

默认登录：**op01 / op01**

## 本地开发

```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
set GLASSDRAW_DB=data\glassdraw.db
python -m uvicorn backend.main:app --reload --port 13411
```

## 测试

```bash
pytest
```

## API 前缀

- `/api/v1/furnace/...` 炉温机次
- `/api/v1/anneal/...` 退火曲线
- `/api/v1/gauges/...` 测厚联检
- `/api/v1/shipping/...` 出窑与窑位

切口说明见 `CUTS.md`。