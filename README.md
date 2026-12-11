# SweepSlate 刻针台

## 本机 Python 3.11 标准库

```sh
PYTHONPATH=src python3 -m unittest discover -s tests -p 'test_*.py'
PYTHONPATH=src python3 -m sweepslate --room work/demo demo
./run --room work/fault fault-replay
./run --room work/bench bench 51
```

常规样品跨两间工作室转移整幅许可并实刻，查询可在独立进程执行。请为新实验使用新工作间。`pair-demo` 演示独立分件，`reverse-demo` 演示青色轴换向，`handoff-demo` 演示局部已刻的续交。

## 两间工作室

```sh
./run --room work/survey register examples/plate.json
./run --room work/survey ingest slate examples/page-a.json
./run --room work/survey ingest slate examples/page-b.json
./run --room work/survey report slate
./run --room work/survey issue slate pair
./run --room work/survey export slate work/slate-pass.json
./run --room work/etch install chase work/slate-pass.json
./run --room work/etch serve --port 23610
```

`POST /cut`、`POST /reverse` 接收与终端相同的 JSON。`GET /piece/chase/left` 与 `GET /receipt/chase/first` 支持核实实体进度和回执。见[业务契约](docs/SPEC.md)和[结构说明](docs/DESIGN.md)。

## 可选 Docker Compose

```sh
docker compose up -d --build
docker compose logs app
docker compose down
```
