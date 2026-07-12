#!/usr/bin/env python3
"""邮件接收器 - 基于 rurl.vip API"""
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import urllib.request
import urllib.parse
import json
import threading
import webbrowser

BASE_URL = "https://api.rurl.vip"

# ──────────────────── API 调用 ────────────────────
def api_get(url, params):
    """GET 请求"""
    query = urllib.parse.urlencode(params)
    full_url = f"{url}?{query}"
    req = urllib.request.Request(full_url, headers={"User-Agent": "MailReceiver/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8")

def api_post(url, data):
    """POST 请求"""
    encoded = urllib.parse.urlencode(data).encode("utf-8")
    req = urllib.request.Request(url, data=encoded, headers={
        "Content-Type": "application/x-www-form-urlencoded",
        "User-Agent": "MailReceiver/1.0"
    })
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


# ──────────────────── GUI ────────────────────
class MailReceiverApp:
    def __init__(self, root):
        self.root = root
        self.root.title("邮件接收器 - rurl.vip")
        self.root.geometry("860x680")
        self.root.minsize(700, 500)

        # 样式
        style = ttk.Style()
        style.theme_use("clam")

        # ── 顶部认证区 ──
        auth_frame = ttk.LabelFrame(root, text="API 认证", padding=10)
        auth_frame.pack(fill="x", padx=10, pady=(10, 5))

        ttk.Label(auth_frame, text="用户名:").grid(row=0, column=0, sticky="e", padx=(0, 5))
        self.user_var = tk.StringVar(value="a313931032")
        ttk.Entry(auth_frame, textvariable=self.user_var, width=25).grid(row=0, column=1, sticky="w")

        ttk.Label(auth_frame, text="Token:").grid(row=0, column=2, sticky="e", padx=(20, 5))
        self.token_var = tk.StringVar(value="changeMe")
        ttk.Entry(auth_frame, textvariable=self.token_var, width=30, show="*").grid(row=0, column=3, sticky="w")

        self.show_token = tk.BooleanVar(value=False)
        ttk.Checkbutton(auth_frame, text="显示", variable=self.show_token,
                        command=self._toggle_token).grid(row=0, column=4, padx=5)

        ttk.Button(auth_frame, text="打开 rurl.vip", command=lambda: webbrowser.open("https://api.rurl.vip")).grid(row=0, column=5, padx=(10, 0))

        # ── Notebook (Tab) ──
        notebook = ttk.Notebook(root)
        notebook.pack(fill="both", expand=True, padx=10, pady=5)

        self._build_receive_tab(notebook)
        self._build_create_tab(notebook)
        self._build_password_tab(notebook)

        # 状态栏
        self.status_var = tk.StringVar(value="就绪")
        ttk.Label(root, textvariable=self.status_var, relief="sunken", anchor="w", padding=(5, 2)).pack(fill="x", side="bottom")

    def _toggle_token(self):
        show = self.show_token.get()
        for w in self.root.winfo_children():
            if isinstance(w, ttk.LabelFrame):
                for child in w.winfo_children():
                    if isinstance(child, ttk.Entry) and child.cget("show") in ("*", ""):
                        child.configure(show="" if show else "*")

    # ───── 接收邮件 ─────
    def _build_receive_tab(self, notebook):
        tab = ttk.Frame(notebook, padding=10)
        notebook.add(tab, text="📥 接收邮件")

        # 参数输入
        f = ttk.Frame(tab)
        f.pack(fill="x")

        ttk.Label(f, text="收件人 *").grid(row=0, column=0, sticky="w")
        self.recv_receiver = tk.StringVar()
        ttk.Entry(f, textvariable=self.recv_receiver, width=30).grid(row=1, column=0, sticky="w", padx=(0, 10))

        ttk.Label(f, text="发件人").grid(row=0, column=1, sticky="w")
        self.recv_sender = tk.StringVar()
        ttk.Entry(f, textvariable=self.recv_sender, width=30).grid(row=1, column=1, sticky="w", padx=(0, 10))

        ttk.Label(f, text="时间").grid(row=0, column=2, sticky="w")
        self.recv_time = tk.StringVar()
        ttk.Entry(f, textvariable=self.recv_time, width=22).grid(row=1, column=2, sticky="w", padx=(0, 10))

        ttk.Label(f, text="主题关键词").grid(row=2, column=0, sticky="w", pady=(8, 0))
        self.recv_subject = tk.StringVar()
        ttk.Entry(f, textvariable=self.recv_subject, width=30).grid(row=3, column=0, sticky="w", padx=(0, 10))

        ttk.Label(f, text="格式").grid(row=2, column=1, sticky="w", pady=(8, 0))
        self.recv_type = ttk.Combobox(f, values=["json", "html"], width=8, state="readonly")
        self.recv_type.set("json")
        self.recv_type.grid(row=3, column=1, sticky="w", padx=(0, 10))

        self.btn_fetch = ttk.Button(f, text="🔍 查询邮件", command=self._thread_fetch)
        self.btn_fetch.grid(row=3, column=2, sticky="w")

        # 结果区域
        result_frame = ttk.LabelFrame(tab, text="查询结果", padding=5)
        result_frame.pack(fill="both", expand=True, pady=(10, 0))

        self.mail_text = scrolledtext.ScrolledText(result_frame, wrap="word", state="disabled",
                                                    font=("PingFang SC", 11))
        self.mail_text.pack(fill="both", expand=True)

    def _thread_fetch(self):
        self.btn_fetch.configure(state="disabled")
        self.status_var.set("查询中...")
        threading.Thread(target=self._do_fetch, daemon=True).start()

    def _do_fetch(self):
        try:
            receiver = self.recv_receiver.get().strip()
            if not receiver:
                self._show_error("请填写收件人")
                return

            auth = self._get_auth()
            if not auth: return

            params = {"user": auth["user"], "token": auth["token"], "receiver": receiver}
            sender = self.recv_sender.get().strip()
            time = self.recv_time.get().strip()
            subject = self.recv_subject.get().strip()
            rtype = self.recv_type.get()
            if sender: params["sender"] = sender
            if time: params["time"] = time
            if subject: params["subject"] = subject
            if rtype: params["type"] = rtype

            raw = api_get(f"{BASE_URL}/mail/get", params)

            self.root.after(0, lambda: self._display_result(raw, rtype))
        except Exception as e:
            self.root.after(0, lambda: self._show_error(str(e)))
        finally:
            self.root.after(0, lambda: self.btn_fetch.configure(state="normal"))
            self.root.after(0, lambda: self.status_var.set("就绪"))

    def _display_result(self, raw, rtype):
        self.mail_text.configure(state="normal")
        self.mail_text.delete("1.0", "end")
        if rtype == "html":
            self.mail_text.insert("end", raw)
        else:
            try:
                data = json.loads(raw)
                if data.get("result") == "ok" and data.get("msg"):
                    count = len(data["msg"])
                    self.status_var.set(f"共 {count} 封邮件")
                    for i, m in enumerate(data["msg"]):
                        self.mail_text.insert("end", f"{'─'*50}\n")
                        self.mail_text.insert("end", f"#{i+1}  主题: {m.get('subject','无')}\n")
                        self.mail_text.insert("end", f"时间: {m.get('time','')}\n")
                        self.mail_text.insert("end", f"发件: {m.get('sender','')}\n")
                        self.mail_text.insert("end", f"收件: {m.get('receiver','')}\n")
                        self.mail_text.insert("end", f"{'─'*50}\n")
                        self.mail_text.insert("end", f"{m.get('content','(空)')}\n\n")
                else:
                    self.mail_text.insert("end", json.dumps(data, ensure_ascii=False, indent=2))
            except json.JSONDecodeError:
                self.mail_text.insert("end", raw)
        self.mail_text.configure(state="disabled")

    # ───── 创建账号 ─────
    def _build_create_tab(self, notebook):
        tab = ttk.Frame(notebook, padding=10)
        notebook.add(tab, text="➕ 创建账号")

        f = ttk.Frame(tab)
        f.pack(fill="x")

        ttk.Label(f, text="自定义域名 *").grid(row=0, column=0, sticky="w")
        self.cr_domain = tk.StringVar()
        ttk.Entry(f, textvariable=self.cr_domain, width=30).grid(row=1, column=0, sticky="w", padx=(0, 15))

        ttk.Label(f, text="邮箱账号 *").grid(row=0, column=1, sticky="w")
        self.cr_email = tk.StringVar()
        ttk.Entry(f, textvariable=self.cr_email, width=30).grid(row=1, column=1, sticky="w", padx=(0, 15))

        ttk.Label(f, text="邮箱密码 *").grid(row=0, column=2, sticky="w")
        self.cr_password = tk.StringVar()
        ttk.Entry(f, textvariable=self.cr_password, width=25, show="*").grid(row=1, column=2, sticky="w")

        self.btn_create = ttk.Button(f, text="✅ 创建账号", command=self._thread_create)
        self.btn_create.grid(row=1, column=3, padx=(15, 0))

        self.create_result = ttk.Label(tab, text="", font=("PingFang SC", 11))
        self.create_result.pack(anchor="w", pady=(15, 0))

    def _thread_create(self):
        self.btn_create.configure(state="disabled")
        threading.Thread(target=self._do_create, daemon=True).start()

    def _do_create(self):
        try:
            auth = self._get_auth()
            if not auth: return
            domain = self.cr_domain.get().strip()
            email = self.cr_email.get().strip()
            password = self.cr_password.get().strip()
            if not domain or not email or not password:
                self._show_error("请填写所有必填项")
                return

            data = {"username": auth["user"], "token": auth["token"],
                    "domain": domain, "email": email, "password": password}
            result = api_post(f"{BASE_URL}/mail/user/insert", data)
            if result.get("result") == "ok":
                self.root.after(0, lambda: self.create_result.configure(
                    text="✅ 账号创建成功", foreground="green"))
            else:
                self.root.after(0, lambda: self.create_result.configure(
                    text=f"❌ 失败: {result.get('msg', result)}", foreground="red"))
        except Exception as e:
            self.root.after(0, lambda: self.create_result.configure(text=f"异常: {e}", foreground="red"))
        finally:
            self.root.after(0, lambda: self.btn_create.configure(state="normal"))

    # ───── 修改密码 ─────
    def _build_password_tab(self, notebook):
        tab = ttk.Frame(notebook, padding=10)
        notebook.add(tab, text="🔒 修改密码")

        f = ttk.Frame(tab)
        f.pack(fill="x")

        ttk.Label(f, text="邮箱地址 *").grid(row=0, column=0, sticky="w")
        self.pw_username = tk.StringVar()
        ttk.Entry(f, textvariable=self.pw_username, width=30).grid(row=1, column=0, sticky="w", padx=(0, 15))

        ttk.Label(f, text="旧密码 *").grid(row=0, column=1, sticky="w")
        self.pw_old = tk.StringVar()
        ttk.Entry(f, textvariable=self.pw_old, width=25, show="*").grid(row=1, column=1, sticky="w", padx=(0, 15))

        ttk.Label(f, text="新密码 (留空随机)").grid(row=0, column=2, sticky="w")
        self.pw_new = tk.StringVar()
        ttk.Entry(f, textvariable=self.pw_new, width=25, show="*").grid(row=1, column=2, sticky="w")

        self.btn_password = ttk.Button(f, text="🔑 修改密码", command=self._thread_changepw)
        self.btn_password.grid(row=1, column=3, padx=(15, 0))

        self.password_result = ttk.Label(tab, text="", font=("PingFang SC", 11))
        self.password_result.pack(anchor="w", pady=(15, 0))

    def _thread_changepw(self):
        self.btn_password.configure(state="disabled")
        threading.Thread(target=self._do_changepw, daemon=True).start()

    def _do_changepw(self):
        try:
            username = self.pw_username.get().strip()
            old_pw = self.pw_old.get().strip()
            new_pw = self.pw_new.get().strip()
            if not username or not old_pw:
                self._show_error("请填写邮箱地址和旧密码")
                return

            params = {"username": username, "oldPassword": old_pw}
            if new_pw: params["newPassword"] = new_pw

            raw = api_get(f"{BASE_URL}/mail/user/changepassword", params)
            data = json.loads(raw)
            if data.get("result") == "ok":
                self.root.after(0, lambda: self.password_result.configure(
                    text=f"✅ {data.get('msg', '密码修改成功')}", foreground="green"))
            else:
                self.root.after(0, lambda: self.password_result.configure(
                    text=f"❌ 失败: {data.get('msg', data)}", foreground="red"))
        except Exception as e:
            self.root.after(0, lambda: self.password_result.configure(text=f"异常: {e}", foreground="red"))
        finally:
            self.root.after(0, lambda: self.btn_password.configure(state="normal"))

    # ───── 工具方法 ─────
    def _get_auth(self):
        user = self.user_var.get().strip()
        token = self.token_var.get().strip()
        if not user or not token:
            self.root.after(0, lambda: messagebox.showwarning("缺少参数", "请填写用户名和 Token"))
            return None
        return {"user": user, "token": token}

    def _show_error(self, msg):
        self.root.after(0, lambda: messagebox.showerror("错误", msg))
        self.root.after(0, lambda: self.status_var.set("就绪"))

def main():
    root = tk.Tk()
    MailReceiverApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()
