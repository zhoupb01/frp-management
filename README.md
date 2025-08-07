# FRP Management Tool

一个基于 Python 和 Tkinter 的 FRP (Fast Reverse Proxy) 连接管理器，提供图形界面来管理多个 FRP 客户端连接。

## 功能特性

- 📊 图形化界面管理 FRP 连接
- 🔧 支持多个连接同时运行
- 💾 连接配置持久化存储
- 📋 实时日志显示
- 🔒 服务器信息安全显示/隐藏
- 🎯 支持 TCP/UDP 代理类型
- 🚀 一键启动/停止连接
- ✏️ 连接编辑和删除功能

## 环境要求

- Python 3.6+
- Windows 操作系统 (需要 frpc.exe)
- Tkinter (通常随 Python 安装)

## 文件结构

```
frp-management/
├── main.py                    # 主程序文件
├── bin/
│   └── frpc.exe              # FRP 客户端可执行文件
├── frpc_temp_configs/        # 临时配置文件目录 (自动创建)
├── app_connections.json      # 连接配置文件 (自动创建)
└── README.md                 # 说明文档
```

## 安装和运行

### 方式一：直接运行 Python 脚本

1. **下载 FRP 客户端**
   - 从 [FRP GitHub Releases](https://github.com/fatedier/frp/releases) 下载对应版本
   - 将 `frpc.exe` 放入 `bin/` 目录

2. **运行程序**
   ```bash
   python main.py
   ```

### 方式二：使用 PyInstaller 打包（推荐）

1. **安装 PyInstaller**
   ```bash
   pip install pyinstaller
   ```

2. **打包成可执行文件**
   ```bash
   pyinstaller --onefile --windowed main.py
   ```
   
   或者使用已配置的 spec 文件（如果存在）：
   ```bash
   pyinstaller main.spec
   ```

3. **运行打包后的程序**
   - 打包完成后，可执行文件位于 `dist/` 目录
   - 双击 `dist/main.exe` 直接运行，无需安装 Python 环境

## 使用说明

### 添加连接

1. 填写连接信息：
   - **FRP 服务器地址**: FRP 服务器的 IP 或域名
   - **FRP 服务器端口**: FRP 服务器端口 (通常为 7000)
   - **Token**: 服务器认证令牌 (可选)
   - **连接名称**: 自定义连接名称
   - **本地端口**: 需要映射的本地端口
   - **本地IP**: 本地服务 IP (默认 127.0.0.1)
   - **远程端口**: 远程访问端口
   - **代理类型**: TCP 或 UDP

2. 点击"添加新连接"保存配置

### 管理连接

- **启动连接**: 选择连接后点击"启动"
- **停止连接**: 选择运行中的连接后点击"停止"  
- **编辑连接**: 选择停止状态的连接后点击"编辑"
- **删除连接**: 选择停止状态的连接后点击"删除"

### 安全功能

- 点击"显示/隐藏服务端信息"按钮可切换敏感信息的可见性
- 服务器地址、端口和 Token 默认以密码形式隐藏

### 日志查看

- 程序底部实时显示所有连接的运行日志
- 显示连接状态变化和错误信息

## 配置文件格式

连接配置存储在 `app_connections.json` 文件中：

```json
[
    {
        "id": "uuid",
        "name": "连接名称",
        "frp_server_addr": "服务器地址",
        "frp_server_port": 7000,
        "token": "认证令牌",
        "type": "tcp",
        "local_ip": "127.0.0.1",
        "local_port": 8080,
        "remote_port": 8080,
        "status": "stopped",
        "pid": null,
        "config_file_path": null
    }
]
```

## 注意事项

- 确保 FRP 服务器配置正确且可访问
- 本地端口不要冲突
- 程序关闭时会自动停止所有运行中的连接
- 临时配置文件会在连接停止时自动清理

## 故障排除

1. **找不到 frpc.exe 错误**
   - 检查 `bin/frpc.exe` 文件是否存在
   - 确保文件路径正确

2. **连接启动失败**
   - 检查服务器地址和端口是否正确
   - 验证 Token 是否有效
   - 确保本地端口未被占用

3. **连接意外断开**
   - 查看日志了解断开原因
   - 检查网络连接
   - 验证服务器配置

## 许可证

本项目基于 MIT 许可证开源。

## 贡献

欢迎提交 Issue 和 Pull Request 来改进这个项目。

## 相关链接

- [FRP 官方文档](https://gofrp.org/docs/)
- [FRP GitHub 仓库](https://github.com/fatedier/frp)