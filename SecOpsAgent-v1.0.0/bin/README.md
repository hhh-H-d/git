# 本地二进制目录（fscan）

漏洞扫描依赖本机 [fscan](https://github.com/shadow1ng/fscan/) 可执行文件。部署总览见 [docs/deploy.md](../docs/deploy.md)。

## 文件命名（重要）

默认路径为相对项目根的 **`bin/fscan`**（Windows 为 **`bin/fscan.exe`**）。平台按此固定名查找，**不要**保留下载包自带的版本号后缀。

| 系统 | 正确文件名 | 错误示例（无法被默认配置识别） |
|------|------------|--------------------------------|
| macOS / Linux | `bin/fscan` | `bin/fscan_1.8.4`、`bin/fscan-amd64`、`bin/fscan_linux` |
| Windows | `bin/fscan.exe` | `bin/fscan_1.8.4.exe`、`bin/fscan_windows_amd64.exe` |

若从 GitHub Releases 下载后文件名带版本号，请重命名：

```bash
# 示例：下载得到 fscan_1.8.4 后
mv bin/fscan_1.8.4 bin/fscan
chmod +x bin/fscan
```

```bat
REM Windows 示例
ren bin\fscan_1.8.4.exe fscan.exe
```

只有在系统设置里把 `fscan_path` 改成自定义路径时，才可使用其它文件名；**推荐始终使用默认名**，避免发布包与文档不一致。

下载：https://github.com/shadow1ng/fscan/releases

路径在 SQLite 应用配置 `fscan_path` 中保存，默认：

```
bin/fscan
```

Unix 下请赋予执行权限：

```bash
chmod +x bin/fscan
```

可用 `./scripts/deploy.sh check` 检查是否已放置可执行文件。正式发布包会内置 `bin/fscan`。

Agent 通过 `fscan_scan` / `fscan_scan_file` 调用，对齐官方用法：

```bash
# Web 目标
bin/fscan -u https://example.com -silent -nobr -o result.json -f json

# URL 列表
bin/fscan -uf urls.txt -silent -nobr -o result.json -f json

# 主机 / 网段
bin/fscan -h 192.168.1.1/24 -silent -nobr -p 80,443,22 -o result.json -f json
```

说明：
- 默认 `-silent` + `-f json`，便于解析 NDJSON / 结果文件
- 默认 `-nobr` 禁用弱口令爆破；需要全量 POC 时工具可加 `-full`
- 仅对授权目标扫描
