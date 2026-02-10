# -*- coding: utf-8 -*-
"""
DeepSeek API GUI Tool (版本 7.0 - 纯净直连版)

这是一个使用 tkinter 制作的简单桌面应用，用于连接 DeepSeek API。
功能：
1. 【返回起点】移除了所有代理设置，用于测试直接网络连接。
2. 基于稳定版本，修复了多线程操作GUI导致的崩溃问题。
3. 实现了首次运行自动创建配置文件、智能读取API Key等全部基础功能。
"""

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import os
import sys
import threading
from openai import OpenAI
# 注意：此版本不主动导入 httpx，也不进行任何代理配置

# DeepSeek API 的基础 URL
DEEPSEEK_BASE_URL = "https://api.deepseek.com/v1"
# 定义配置文件名
API_FILE_NAME = "api_key.txt"
CONFIG_FILE_NAME = "config.txt"

# --- 核心功能 ---

def load_api_key():
    """
    严格地从 api_key.txt 文件中加载方括号 [] 内的 API Key。
    """
    try:
        with open(API_FILE_NAME, "r", encoding="utf-8") as f:
            content = f.read().strip()
            if content.startswith('[') and content.endswith(']'):
                key = content[1:-1].strip()
                if key:
                    return key
        return None
    except FileNotFoundError:
        return None

def load_config():
    """
    从配置文件中加载系统提示词和模型设置
    """
    config = {
        'system_prompt': '你是一个专业的人工客服助手，擅长与海外客户进行友好、准确的沟通。请用清晰、礼貌的语言帮助解决客户问题。',
        'model': 'deepseek-chat'
    }
    try:
        with open(CONFIG_FILE_NAME, "r", encoding="utf-8") as f:
            lines = f.readlines()
            for line in lines:
                line = line.strip()
                if line.startswith('system_prompt='):
                    config['system_prompt'] = line[14:]
                elif line.startswith('model='):
                    config['model'] = line[6:]
    except FileNotFoundError:
        pass
    return config

def save_config(system_prompt, model):
    """
    保存配置到文件
    """
    try:
        with open(CONFIG_FILE_NAME, "w", encoding="utf-8") as f:
            f.write(f"system_prompt={system_prompt}\n")
            f.write(f"model={model}\n")
    except Exception as e:
        print(f"保存配置失败: {e}")

# --- GUI 界面 ---
class DeepSeekApp:
    def __init__(self, root):
        self.root = root
        self.root.title("DeepSeek API 小工具 (纯净直连版)")
        self.root.geometry("800x650")

        main_frame = ttk.Frame(root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)

        api_frame = ttk.LabelFrame(main_frame, text="API Key", padding="5")
        api_frame.pack(fill=tk.X, expand=True, pady=5)
        
        self.api_key = load_api_key()
        key_display = "API Key 已成功加载"
        self.api_key_label = ttk.Label(api_frame, text=key_display, foreground="green")
        self.api_key_label.pack(fill=tk.X, expand=True)

        settings_frame = ttk.Frame(main_frame)
        settings_frame.pack(fill=tk.X, expand=True, pady=5)
        settings_frame.columnconfigure(1, weight=1)

        ttk.Label(settings_frame, text="系统提示词预设 (客服助手设置):").grid(row=0, column=0, sticky="w", padx=5)
        self.system_prompt_text = scrolledtext.ScrolledText(settings_frame, height=8, wrap=tk.WORD)
        self.system_prompt_text.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        
        config = load_config()
        self.system_prompt_text.insert(tk.END, config['system_prompt'])

        ttk.Label(settings_frame, text="选择模型:").grid(row=2, column=0, sticky="w", padx=5)
        self.model_var = tk.StringVar()
        self.model_combo = ttk.Combobox(settings_frame, textvariable=self.model_var)
        self.model_combo['values'] = ('deepseek-chat', 'deepseek-coder')
        self.model_combo.grid(row=2, column=1, sticky="ew")
        self.model_combo.set(config['model'])

        save_frame = ttk.Frame(settings_frame)
        save_frame.grid(row=3, column=0, columnspan=2, pady=10)
        self.save_preset_button = ttk.Button(save_frame, text="保存预设", command=self.save_preset)
        self.save_preset_button.pack(side=tk.LEFT, padx=5)

        conversation_frame = ttk.Frame(main_frame)
        conversation_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        conversation_frame.rowconfigure(1, weight=3)
        conversation_frame.rowconfigure(3, weight=5)
        conversation_frame.columnconfigure(0, weight=1)

        ttk.Label(conversation_frame, text="客户问题/需求:").grid(row=0, column=0, sticky="w", pady=(5,0))
        self.user_prompt_text = scrolledtext.ScrolledText(conversation_frame, height=6, wrap=tk.WORD)
        self.user_prompt_text.grid(row=1, column=0, sticky="nsew")

        ttk.Label(conversation_frame, text="AI客服回复 (人性化交流):").grid(row=2, column=0, sticky="w", pady=(10,0))
        self.result_text = scrolledtext.ScrolledText(conversation_frame, height=15, wrap=tk.WORD, state=tk.DISABLED)
        self.result_text.grid(row=3, column=0, sticky="nsew")
        
        action_frame = ttk.Frame(main_frame, padding="5")
        action_frame.pack(fill=tk.X, expand=True)

        self.send_button = ttk.Button(action_frame, text="生成客服回复", command=self.send_request)
        self.send_button.pack(side=tk.RIGHT)

    def save_preset(self):
        """保存预设配置"""
        system_prompt = self.system_prompt_text.get("1.0", tk.END).strip()
        model = self.model_var.get()
        save_config(system_prompt, model)
        messagebox.showinfo("保存成功", "预设配置已保存！")

    def send_request(self):
        """主线程函数：准备数据，更新UI为“加载中”，并启动后台线程"""
        if not self.api_key:
            messagebox.showerror("错误", "API Key 未加载，请检查 api_key.txt 文件！")
            return
        
        user_prompt = self.user_prompt_text.get("1.0", tk.END).strip()
        if not user_prompt:
            messagebox.showwarning("警告", "请输入您的问题！")
            return

        self.send_button.config(state=tk.DISABLED)
        self.result_text.config(state=tk.NORMAL)
        self.result_text.delete('1.0', tk.END)
        self.result_text.insert(tk.END, "正在请求，请稍候...\n\n")
        self.result_text.config(state=tk.DISABLED)
        
        system_prompt = self.system_prompt_text.get("1.0", tk.END).strip()
        model = self.model_var.get()
        
        thread = threading.Thread(
            target=self.run_api_call_in_thread, 
            args=(system_prompt, user_prompt, model)
        )
        thread.daemon = True
        thread.start()

    def run_api_call_in_thread(self, system_prompt, user_prompt, model):
        """后台线程函数：直接创建OpenAI客户端，不进行任何代理设置"""
        try:
            # 创建一个最简单的OpenAI客户端，它会尝试直接连接网络
            client = OpenAI(
                api_key=self.api_key,
                base_url=DEEPSEEK_BASE_URL
            )
            
            messages = [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}] if system_prompt else [{"role": "user", "content": user_prompt}]

            response = client.chat.completions.create(model=model, messages=messages, stream=False)
            result = response.choices[0].message.content
        except Exception as e:
            result = f"发生错误：\n{str(e)}"
        
        self.root.after(0, self.update_gui_with_result, result)

    def update_gui_with_result(self, result):
        """主线程函数：用后台传来的结果更新GUI"""
        self.result_text.config(state=tk.NORMAL)
        self.result_text.delete('1.0', tk.END)
        self.result_text.insert(tk.END, result)
        self.result_text.config(state=tk.DISABLED)
        self.send_button.config(state=tk.NORMAL)


# --- 程序入口 ---
def first_run_setup():
    file_template = "[]"
    try:
        with open(API_FILE_NAME, "w", encoding="utf-8") as f:
            f.write(file_template)

        temp_root = tk.Tk()
        temp_root.withdraw()
        messagebox.showinfo(
            "首次运行设置",
            f"欢迎！已为您创建配置文件 '{API_FILE_NAME}'... \n\n请将您的 API Key **直接粘贴到方括号内**。\n\n例如: [sk-xxxxxxxx]\n\n完成后请保存文件，然后重新运行本程序。"
        )
        temp_root.destroy()
        return True
    except Exception as e:
        temp_root = tk.Tk()
        temp_root.withdraw()
        messagebox.showerror("创建文件失败", f"创建配置文件 '{API_FILE_NAME}' 时发生错误：\n{e}")
        return True

if __name__ == "__main__":
    if not os.path.exists(API_FILE_NAME):
        if first_run_setup():
            sys.exit()

    api_key_value = load_api_key()
    if not api_key_value:
        root = tk.Tk()
        root.withdraw()
        messagebox.showwarning("API Key 未填写", f"无法从 '{API_FILE_NAME}' 中读取到有效的 API Key...\n\n请确保您的 Key 已被正确填写在文件的方括号 [] 内部。")
        root.destroy()
        sys.exit()
    
    root = tk.Tk()
    app = DeepSeekApp(root)
    root.mainloop()