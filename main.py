import tkinter as tk
from tkinter import messagebox, scrolledtext
import json
import os
import subprocess
import threading
import uuid
import time
from queue import Queue

# --- 配置项 ---
FRP_BIN_PATH = "bin/frpc.exe"  # frpc.exe 的路径，请根据实际情况修改
APP_CONFIG_FILE = "app_connections.json"  # 应用程序保存连接配置的文件
TEMP_FRP_CONFIG_DIR = "frpc_temp_configs"  # 临时frpc JSON配置文件存放目录

# 存储当前运行的frp进程
# key: connection_id (uuid), value: {'process': subprocess.Popen, 'config_file': str, 'status': str, 'log_queue': Queue}
running_frp_processes = {}
log_queues = {}  # key: connection_id, value: Queue for logs


class FrpManagerApp:
    def __init__(self, master):
        self.master = master
        master.title("FRP Connection Manager")
        master.geometry("1000x700")  # 调整窗口大小

        # 确保临时配置目录存在
        os.makedirs(TEMP_FRP_CONFIG_DIR, exist_ok=True)

        self.connections = self.load_connections()

        self.create_widgets()
        self.populate_connection_list()

        # 检查frpc.exe是否存在
        if not os.path.exists(FRP_BIN_PATH):
            messagebox.showerror("错误", f"找不到 frpc.exe。请检查路径：{FRP_BIN_PATH}")
            self.add_button.config(state=tk.DISABLED)
            self.master.update_idletasks()  # 确保禁用状态立即更新

        # 在窗口关闭时执行清理
        master.protocol("WM_DELETE_WINDOW", self.on_closing)

    def create_widgets(self):
        # --- 连接输入区域 ---
        input_frame = tk.LabelFrame(self.master, text="新建/编辑 FRP 连接")
        input_frame.pack(padx=10, pady=5, fill="x")

        # Row 0: FRP 服务器地址
        tk.Label(input_frame, text="FRP 服务器地址:").grid(row=0, column=0, padx=5, pady=2, sticky="w")
        self.server_addr_entry = tk.Entry(input_frame, width=40, show='*')
        self.server_addr_entry.grid(row=0, column=1, padx=5, pady=2, sticky="ew")

        # Row 1: FRP 服务器端口
        tk.Label(input_frame, text="FRP 服务器端口:").grid(row=1, column=0, padx=5, pady=2, sticky="w")
        self.server_port_entry = tk.Entry(input_frame, width=40, show='*')
        self.server_port_entry.grid(row=1, column=1, padx=5, pady=2, sticky="ew")

        # Row 2: Token (可选)
        tk.Label(input_frame, text="Token (可选):").grid(row=2, column=0, padx=5, pady=2, sticky="w")
        self.token_entry = tk.Entry(input_frame, width=40, show='*')
        self.token_entry.grid(row=2, column=1, padx=5, pady=2, sticky="ew")

        # Row 3: 显示/隐藏服务端信息按钮
        self.toggle_server_info_button = tk.Button(input_frame, text="显示服务端信息", command=self.toggle_server_info_visibility)
        self.toggle_server_info_button.grid(row=0, column=2, rowspan=3, padx=5, pady=2, sticky="ns") # Spans 3 rows

        # Row 4 (was 3): 连接名称
        tk.Label(input_frame, text="连接名称:").grid(row=4, column=0, padx=5, pady=2, sticky="w")
        self.name_entry = tk.Entry(input_frame, width=40)
        self.name_entry.grid(row=4, column=1, padx=5, pady=2, sticky="ew")

        # Row 5 (was 4): 本地端口
        tk.Label(input_frame, text="本地端口:").grid(row=5, column=0, padx=5, pady=2, sticky="w")
        self.local_port_entry = tk.Entry(input_frame, width=40)
        self.local_port_entry.grid(row=5, column=1, padx=5, pady=2, sticky="ew")

        # Row 6 (was 5): 本地IP
        tk.Label(input_frame, text="本地IP:").grid(row=6, column=0, padx=5, pady=2, sticky="w")
        self.local_ip_entry = tk.Entry(input_frame, width=40)
        self.local_ip_entry.grid(row=6, column=1, padx=5, pady=2, sticky="ew")
        self.local_ip_entry.insert(0, "127.0.0.1")

        # Row 7 (was 6): 远程端口
        tk.Label(input_frame, text="远程端口:").grid(row=7, column=0, padx=5, pady=2, sticky="w")
        self.remote_port_entry = tk.Entry(input_frame, width=40)
        self.remote_port_entry.grid(row=7, column=1, padx=5, pady=2, sticky="ew")

        # Row 8 (was 7): 代理类型
        tk.Label(input_frame, text="代理类型:").grid(row=8, column=0, padx=5, pady=2, sticky="w")
        self.proxy_type_var = tk.StringVar(self.master)
        self.proxy_type_var.set("tcp")  # 默认值
        self.proxy_type_option = tk.OptionMenu(input_frame, self.proxy_type_var, "tcp", "udp")
        self.proxy_type_option.grid(row=8, column=1, padx=5, pady=2, sticky="ew")

        # Row 9 (was 8): 添加新连接按钮
        self.add_button = tk.Button(input_frame, text="添加新连接", command=self.add_connection)
        self.add_button.grid(row=9, column=0, columnspan=2, pady=10)

        # --- 连接列表区域 ---
        list_frame = tk.LabelFrame(self.master, text="FRP 连接列表")
        list_frame.pack(padx=10, pady=5, fill="both", expand=True)

        self.connection_listbox = tk.Listbox(list_frame, height=10, selectmode=tk.SINGLE, exportselection=0)
        self.connection_listbox.pack(side=tk.LEFT, fill="both", expand=True)
        self.connection_listbox.bind("<<ListboxSelect>>", self.on_connection_select)

        scrollbar = tk.Scrollbar(list_frame, command=self.connection_listbox.yview)
        scrollbar.pack(side=tk.RIGHT, fill="y")
        self.connection_listbox.config(yscrollcommand=scrollbar.set)

        button_frame = tk.Frame(list_frame)
        button_frame.pack(side=tk.RIGHT, padx=5)

        self.start_button = tk.Button(button_frame, text="启动", command=self.start_selected_connection)
        self.start_button.pack(pady=5, fill="x")

        self.stop_button = tk.Button(button_frame, text="停止", command=self.stop_selected_connection)
        self.stop_button.pack(pady=5, fill="x")

        self.edit_button = tk.Button(button_frame, text="编辑", command=self.edit_selected_connection)
        self.edit_button.pack(pady=5, fill="x")

        self.delete_button = tk.Button(button_frame, text="删除", command=self.delete_selected_connection)
        self.delete_button.pack(pady=5, fill="x")

        # --- 日志输出区域 ---
        log_frame = tk.LabelFrame(self.master, text="FRP 进程日志")
        log_frame.pack(padx=10, pady=5, fill="both", expand=True)

        self.log_text = scrolledtext.ScrolledText(log_frame, wrap=tk.WORD, state=tk.DISABLED, height=10)
        self.log_text.pack(fill="both", expand=True)

        # 定时检查日志队列更新UI
        self.master.after(100, self.check_log_queues)

    def load_connections(self):
        """从 JSON 文件加载连接配置"""
        if os.path.exists(APP_CONFIG_FILE):
            try:
                with open(APP_CONFIG_FILE, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except json.JSONDecodeError as e:
                messagebox.showerror("错误", f"加载配置文件失败：{e}\n文件可能已损坏，将创建一个新的。")
                return []
        return []

    def save_connections(self):
        """将连接配置保存到 JSON 文件"""
        try:
            with open(APP_CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.connections, f, indent=4, ensure_ascii=False)
        except Exception as e:
            messagebox.showerror("保存错误", f"保存配置文件失败：{e}")

    def populate_connection_list(self):
        """填充连接列表框"""
        self.connection_listbox.delete(0, tk.END)
        for conn in self.connections:
            status_text = "运行中" if conn.get("status") == "running" else "已停止"
            display_text = f"[{status_text}] {conn['name']} (本地:{conn['local_port']} -> 远程:{conn['remote_port']})"
            self.connection_listbox.insert(tk.END, display_text)

    def clear_input_fields(self):
        """清空输入框"""
        self.name_entry.delete(0, tk.END)
        self.server_addr_entry.delete(0, tk.END)
        self.server_addr_entry.config(show='*')
        self.server_port_entry.delete(0, tk.END)
        self.server_port_entry.config(show='*')
        self.token_entry.delete(0, tk.END)
        self.token_entry.config(show='*')
        if hasattr(self, 'toggle_server_info_button'):
            self.toggle_server_info_button.config(text="显示服务端信息")
        self.local_port_entry.delete(0, tk.END)
        self.local_ip_entry.delete(0, tk.END)
        self.local_ip_entry.insert(0, "127.0.0.1")
        self.remote_port_entry.delete(0, tk.END)
        self.proxy_type_var.set("tcp")  # 恢复默认值

    def get_selected_connection_index(self, show_warning=True):
        """获取当前选中的连接索引"""
        selected_indices = self.connection_listbox.curselection()
        if not selected_indices:
            if show_warning:
                messagebox.showwarning("提示", "请先选择一个连接！")
            return None
        return selected_indices[0]

    def on_connection_select(self, event):
        """当列表框选择变化时，填充输入框或更新按钮状态"""
        selected_index = self.get_selected_connection_index(show_warning=False)
        if selected_index is not None:
            conn = self.connections[selected_index]
            self.clear_input_fields()
            self.name_entry.insert(0, conn.get('name', ''))
            self.server_addr_entry.insert(0, conn.get('frp_server_addr', ''))
            self.server_port_entry.insert(0, str(conn.get('frp_server_port', '')))
            self.token_entry.insert(0, conn.get('token', ''))
            self.local_port_entry.insert(0, str(conn.get('local_port', '')))
            self.local_ip_entry.delete(0, tk.END)
            self.local_ip_entry.insert(0, conn.get('local_ip', '127.0.0.1'))
            self.remote_port_entry.insert(0, str(conn.get('remote_port', '')))
            self.proxy_type_var.set(conn.get('type', 'tcp'))

            # 根据状态启用/禁用按钮
            if conn.get('status') == 'running':
                self.start_button.config(state=tk.DISABLED)
                self.stop_button.config(state=tk.NORMAL)
                self.edit_button.config(state=tk.DISABLED)
                self.delete_button.config(state=tk.DISABLED)
            else:
                self.start_button.config(state=tk.NORMAL)
                self.stop_button.config(state=tk.DISABLED)
                self.edit_button.config(state=tk.NORMAL)
                self.delete_button.config(state=tk.NORMAL)
        else:
            self.clear_input_fields()
            self.start_button.config(state=tk.DISABLED)
            self.stop_button.config(state=tk.DISABLED)
            self.edit_button.config(state=tk.DISABLED)
            self.delete_button.config(state=tk.DISABLED)

    def toggle_server_info_visibility(self):
        """切换服务端信息字段的可见性"""
        current_show_state = self.server_addr_entry.cget('show')
        new_show_state = '' if current_show_state == '*' else '*'
        button_text = "隐藏服务端信息" if new_show_state == '' else "显示服务端信息"

        self.server_addr_entry.config(show=new_show_state)
        self.server_port_entry.config(show=new_show_state)
        self.token_entry.config(show=new_show_state)
        self.toggle_server_info_button.config(text=button_text)

    def add_connection(self):
        """添加一个新的 frp 连接到列表"""
        name = self.name_entry.get().strip()
        server_addr = self.server_addr_entry.get().strip()
        server_port_str = self.server_port_entry.get().strip()
        token = self.token_entry.get().strip()
        local_port_str = self.local_port_entry.get().strip()
        local_ip = self.local_ip_entry.get().strip() or "127.0.0.1"
        remote_port_str = self.remote_port_entry.get().strip()
        proxy_type = self.proxy_type_var.get()

        if not all([name, server_addr, server_port_str, local_port_str, remote_port_str]): # local_ip 不是必填项
            messagebox.showwarning("输入错误", "请填写所有必填项（连接名称、服务器地址、端口）！")
            return

        try:
            server_port = int(server_port_str)
            local_port = int(local_port_str)
            remote_port = int(remote_port_str)
            if not (1 <= server_port <= 65535 and 1 <= local_port <= 65535 and 1 <= remote_port <= 65535):
                raise ValueError("端口号必须在 1 到 65535 之间。")
        except ValueError as e:
            messagebox.showerror("输入错误", f"端口号无效：{e}")
            return

        # 检查是否已有同名连接 (简单检查，实际可能需要更复杂的唯一性检查)
        if any(c['name'] == name for c in self.connections):
            messagebox.showwarning("警告", f"已存在名为 '{name}' 的连接，请使用其他名称或编辑现有连接。")
            return

        new_connection = {
            "id": str(uuid.uuid4()),
            "name": name,
            "frp_server_addr": server_addr,
            "frp_server_port": server_port,
            "token": token if token else None,
            "type": proxy_type,
            "local_ip": local_ip,
            "local_port": local_port,
            "remote_port": remote_port,
            "status": "stopped",
            "pid": None,
            "config_file_path": None
        }

        self.connections.append(new_connection)
        self.save_connections()
        self.populate_connection_list()
        self.clear_input_fields()
        messagebox.showinfo("成功", f"连接 '{name}' 已添加！")

    def edit_selected_connection(self):
        """编辑选中的 frp 连接"""
        selected_index = self.get_selected_connection_index()
        if selected_index is None:
            return

        conn = self.connections[selected_index]

        name = self.name_entry.get().strip()
        server_addr = self.server_addr_entry.get().strip()
        server_port_str = self.server_port_entry.get().strip()
        token = self.token_entry.get().strip()
        local_port_str = self.local_port_entry.get().strip()
        local_ip = self.local_ip_entry.get().strip() or "127.0.0.1"
        remote_port_str = self.remote_port_entry.get().strip()
        proxy_type = self.proxy_type_var.get()

        if not all([name, server_addr, server_port_str, local_port_str, remote_port_str]):
            messagebox.showwarning("输入错误", "请填写所有必填项！")
            return

        try:
            server_port = int(server_port_str)
            local_port = int(local_port_str)
            remote_port = int(remote_port_str)
            if not (1 <= server_port <= 65535 and 1 <= local_port <= 65535 and 1 <= remote_port <= 65535):
                raise ValueError("端口号必须在 1 到 65535 之间。")
        except ValueError as e:
            messagebox.showerror("输入错误", f"端口号无效：{e}")
            return

        # 检查是否已有同名连接 (排除自身)
        if any(c['name'] == name for i, c in enumerate(self.connections) if i != selected_index):
            messagebox.showwarning("警告", f"已存在名为 '{name}' 的其他连接，请使用其他名称。")
            return

        # 更新连接数据
        conn['name'] = name
        conn['frp_server_addr'] = server_addr
        conn['frp_server_port'] = server_port
        conn['token'] = token if token else None
        conn['type'] = proxy_type
        conn['local_ip'] = local_ip
        conn['local_port'] = local_port
        conn['remote_port'] = remote_port

        self.save_connections()
        self.populate_connection_list()
        self.clear_input_fields()
        messagebox.showinfo("成功", f"连接 '{name}' 已更新！")
        self.connection_listbox.selection_clear(0, tk.END)  # 清除选中，以便重新选择更新状态

    def delete_selected_connection(self):
        """删除选中的 frp 连接"""
        selected_index = self.get_selected_connection_index()
        if selected_index is None:
            return

        conn_to_delete = self.connections[selected_index]

        if conn_to_delete.get("status") == "running":
            messagebox.showwarning("警告", f"连接 '{conn_to_delete['name']}' 正在运行中，请先停止后再删除。")
            return

        if messagebox.askyesno("确认删除", f"确定要删除连接 '{conn_to_delete['name']}' 吗？"):
            del self.connections[selected_index]
            self.save_connections()
            self.populate_connection_list()
            self.clear_input_fields()
            messagebox.showinfo("成功", "连接已删除！")
            self.connection_listbox.selection_clear(0, tk.END)

    def generate_frpc_json_config(self, connection_data):
        """
        根据连接数据生成一个临时的 frpc JSON 配置文件，并返回其路径。
        使用frp新版本（0.50.0+）的JSON配置格式。
        """
        unique_id = str(uuid.uuid4())
        config_file_path = os.path.join(TEMP_FRP_CONFIG_DIR, f"frpc_config_{connection_data['id']}_{unique_id}.json")
        
        local_ip = connection_data.get("local_ip") or "127.0.0.1"

        frpc_config = {
            "serverAddr": connection_data["frp_server_addr"],
            "serverPort": connection_data["frp_server_port"],
            "proxies": [
                {
                    "name": connection_data.get("name", f"proxy_{connection_data['local_port']}_{connection_data['remote_port']}"),
                    "type": connection_data["type"],
                    "localIP": local_ip,
                    "localPort": connection_data["local_port"],
                    "remotePort": connection_data["remote_port"]
                }
            ]
        }

        if connection_data.get("token"):
            frpc_config["auth"] = {
                "method": "token",
                "token": connection_data["token"]
            }

        # 你可以根据frp的JSON配置文档，在此处添加更多配置项
        # 例如：
        # frpc_config["proxies"][0]["healthCheck"] = {"interval": 10, "timeout": 3, "maxFailed": 3} # 驼峰命名
        # frpc_config["tlsEnable"] = True # 驼峰命名

        with open(config_file_path, 'w', encoding='utf-8') as f:
            json.dump(frpc_config, f, indent=4, ensure_ascii=False)

        return config_file_path

    def start_selected_connection(self):
        """启动选中的 frp 连接对应的进程"""
        selected_index = self.get_selected_connection_index()
        if selected_index is None:
            return

        conn = self.connections[selected_index]

        if conn.get("status") == "running":
            messagebox.showwarning("警告", f"连接 '{conn['name']}' 已经运行中！")
            return

        try:
            # 1. 生成frpc的JSON配置文件
            config_file_path = self.generate_frpc_json_config(conn)

            # 2. 启动frpc进程
            command = [FRP_BIN_PATH, "-c", config_file_path]
            process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,  # 确保输出是文本
                encoding='utf-8',  # 使用UTF-8编码，frp日志通常是UTF-8
                creationflags=subprocess.CREATE_NO_WINDOW  # Windows下不显示命令行窗口
            )

            # 3. 更新连接状态和进程信息
            conn['status'] = 'running'
            conn['pid'] = process.pid
            conn['config_file_path'] = config_file_path
            running_frp_processes[conn['id']] = {
                'process': process,
                'config_file': config_file_path,
                'status': 'running'
            }
            # 为该连接创建日志队列
            log_queues[conn['id']] = Queue()

            self.save_connections()
            self.populate_connection_list()  # 更新列表显示状态
            self.on_connection_select(None)  # 更新按钮状态

            self.append_log(f"[{conn['name']}] FRP 进程 {process.pid} 启动成功。")

            # 4. 启动一个线程来读取 frp 进程的输出并更新 GUI 日志
            log_thread = threading.Thread(target=self.read_process_output, args=(process, conn['id'], conn['name']))
            log_thread.daemon = True  # 将线程设置为守护线程
            log_thread.start()

        except FileNotFoundError:
            messagebox.showerror("错误", f"frpc.exe 未找到。请检查路径：{FRP_BIN_PATH}")
        except Exception as e:
            messagebox.showerror("启动错误", f"启动连接 '{conn['name']}' 失败: {e}")
            # 如果启动失败，清理状态
            conn['status'] = 'stopped'
            conn['pid'] = None
            conn['config_file_path'] = None
            if conn['id'] in running_frp_processes:
                del running_frp_processes[conn['id']]
            if conn['id'] in log_queues:
                del log_queues[conn['id']]
            self.save_connections()
            self.populate_connection_list()
            self.on_connection_select(None)

    def stop_selected_connection(self):
        """停止选中的 frp 连接对应的进程"""
        selected_index = self.get_selected_connection_index()
        if selected_index is None:
            return

        conn = self.connections[selected_index]

        if conn.get("status") != "running" or conn['id'] not in running_frp_processes:
            messagebox.showwarning("警告", f"连接 '{conn['name']}' 没有运行或已停止！")
            return

        frp_info = running_frp_processes[conn['id']]
        process = frp_info['process']
        config_file_path = frp_info['config_file']

        try:
            self.append_log(f"[{conn['name']}] 尝试停止 FRP 进程 {process.pid}...")
            process.terminate()  # 尝试优雅终止

            # 等待进程结束，设置超时
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.append_log(f"[{conn['name']}] 进程 {process.pid} 未在5秒内终止，强制杀死。")
                process.kill()  # 强制杀死进程
                process.wait()  # 确保进程完全退出

            # 清理临时配置文件
            if os.path.exists(config_file_path):
                os.remove(config_file_path)
                self.append_log(f"[{conn['name']}] 临时配置文件 {os.path.basename(config_file_path)} 已删除。")

            # 更新连接状态和进程信息
            conn['status'] = 'stopped'
            conn['pid'] = None
            conn['config_file_path'] = None
            del running_frp_processes[conn['id']]
            if conn['id'] in log_queues:
                del log_queues[conn['id']]

            self.save_connections()
            self.populate_connection_list()  # 更新列表显示状态
            self.on_connection_select(None)  # 更新按钮状态

            self.append_log(f"[{conn['name']}] FRP 进程 {process.pid} 已停止。")

        except Exception as e:
            messagebox.showerror("停止错误", f"停止连接 '{conn['name']}' 失败: {e}")

    def read_process_output(self, process, connection_id, connection_name):
        """在一个单独的线程中读取 frp 进程的输出并放入队列"""
        for line in iter(process.stdout.readline, ''):
            if connection_id in log_queues:
                log_queues[connection_id].put(f"[{connection_name} - STDOUT] {line.strip()}")
        for line in iter(process.stderr.readline, ''):
            if connection_id in log_queues:
                log_queues[connection_id].put(f"[{connection_name} - STDERR] {line.strip()}")
        process.wait()  # 等待进程彻底结束
        self.append_log(f"[{connection_name}] FRP 进程 {process.pid} 已退出。")
        # 进程退出后，更新状态
        for conn in self.connections:
            if conn['id'] == connection_id:
                if conn.get('status') == 'running':  # 仅当之前标记为运行时才更新
                    conn['status'] = 'stopped'
                    conn['pid'] = None
                    conn['config_file_path'] = None
                    self.save_connections()
                    self.master.after(100, self.populate_connection_list)  # 在主线程更新UI
                    self.master.after(100, self.on_connection_select, None)  # 确保按钮状态更新
                break
        if connection_id in running_frp_processes:
            del running_frp_processes[connection_id]
        if connection_id in log_queues:
            del log_queues[connection_id]

    def check_log_queues(self):
        """定期从所有日志队列中取出日志并更新到日志文本框"""
        for connection_id in list(log_queues.keys()):  # 使用list()避免在迭代时修改字典
            q = log_queues.get(connection_id)
            if q:
                while not q.empty():
                    log_message = q.get_nowait()
                    self.append_log(log_message)
        self.master.after(100, self.check_log_queues)  # 每100毫秒检查一次

    def append_log(self, message):
        """向日志文本框追加日志信息"""
        self.log_text.config(state=tk.NORMAL)  # 允许写入
        self.log_text.insert(tk.END, f"{time.strftime('%H:%M:%S')} - {message}\n")
        self.log_text.see(tk.END)  # 滚动到最底部
        self.log_text.config(state=tk.DISABLED)  # 禁止写入

    def on_closing(self):
        """窗口关闭时执行的清理操作"""
        if messagebox.askyesno("退出确认", "确定要退出应用程序吗？所有正在运行的 FRP 连接将被停止。"):
            self.append_log("正在退出应用程序，停止所有正在运行的 FRP 进程...")

            # 创建一个要停止的进程的静态列表，以避免在迭代时修改字典导致的问题
            processes_to_stop = list(running_frp_processes.items())

            for conn_id, frp_info in processes_to_stop:
                process = frp_info['process']
                config_file_path = frp_info['config_file']
                try:
                    self.append_log(f"停止进程 {process.pid} ({conn_id})...")
                    process.terminate()
                    process.wait(timeout=2)  # 给予2秒钟停止
                except subprocess.TimeoutExpired:
                    self.append_log(f"进程 {process.pid} 未响应，强制杀死。")
                    process.kill()
                    process.wait() # 确保进程被杀死
                except Exception as e:
                    self.append_log(f"停止进程 {process.pid} 失败: {e}")

                # 清理临时配置文件
                if os.path.exists(config_file_path):
                    try:
                        os.remove(config_file_path)
                        self.append_log(f"临时配置文件 {os.path.basename(config_file_path)} 已删除。")
                    except Exception as e:
                        self.append_log(f"删除配置文件 {os.path.basename(config_file_path)} 失败: {e}")

            # 停止所有进程后，清空字典
            running_frp_processes.clear()
            log_queues.clear()

            # 更新内存中所有连接的状态
            for conn in self.connections:
                conn['status'] = 'stopped'
                conn['pid'] = None
                conn['config_file_path'] = None
            
            self.save_connections()  # 保存最终状态
            self.master.destroy()  # 关闭主窗口


# --- 主程序入口 ---
if __name__ == "__main__":
    root = tk.Tk()
    app = FrpManagerApp(root)
    root.mainloop()
