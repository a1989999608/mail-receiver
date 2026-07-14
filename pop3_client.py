#!/usr/bin/env python3
"""POP3 邮件客户端 - pop3.rurl.vip"""
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import poplib
import email
from email.header import decode_header
from email.utils import parsedate_to_datetime
import threading
import base64
import quopri
import re

# ──────────────────── 邮件解码 ────────────────────
def decode_str(s):
    """解码邮件头中的编码字符串"""
    if s is None:
        return ""
    decoded_parts = decode_header(s)
    result = []
    for part, charset in decoded_parts:
        if isinstance(part, bytes):
            try:
                result.append(part.decode(charset or "utf-8", errors="replace"))
            except Exception:
                result.append(part.decode("utf-8", errors="replace"))
        else:
            result.append(part)
    return "".join(result)

def decode_text_part(part):
    """解码邮件正文"""
    charset = part.get_content_charset() or "utf-8"
    transfer = part.get("Content-Transfer-Encoding", "").lower()
    payload = part.get_payload(decode=False)
    if isinstance(payload, bytes):
        return payload.decode(charset, errors="replace")
    if transfer == "base64" and isinstance(payload, str):
        try:
            return base64.b64decode(payload).decode(charset, errors="replace")
        except Exception:
            return payload
    if transfer == "quoted-printable" and isinstance(payload, str):
        try:
            return quopri.decodestring(payload.encode()).decode(charset, errors="replace")
        except Exception:
            return payload
    return str(payload) if payload else ""

def get_mail_body(msg):
    """从 Message 中提取纯文本正文"""
    if msg.is_multipart():
        for part in msg.walk():
            content_type = part.get_content_type()
            content_disp = str(part.get("Content-Disposition", ""))
            if content_type == "text/plain" and "attachment" not in content_disp:
                return decode_text_part(part)
        # fallback: 取第一个 text/html
        for part in msg.walk():
            if part.get_content_type() == "text/html":
                return decode_text_part(part)
        return "(无文本内容)"
    else:
        return decode_text_part(msg)


# ──────────────────── GUI ────────────────────
class POP3ClientApp:
    def __init__(self, root):
        self.root = root
        self.root.title("POP3 邮件客户端 - pop3.rurl.vip")
        self.root.geometry("900x680")
        self.root.minsize(750, 500)

        style = ttk.Style()
        style.theme_use("clam")

        # ── 连接设置 ──
        conn_frame = ttk.LabelFrame(root, text="POP3 服务器连接", padding=10)
        conn_frame.pack(fill="x", padx=10, pady=(10, 0))

        # 第一行：服务器 + 端口 + 快捷输入
        ttk.Label(conn_frame, text="服务器:").grid(row=0, column=0, sticky="e", padx=(0, 5))
        self.host_var = tk.StringVar(value="pop3.rurl.vip")
        ttk.Entry(conn_frame, textvariable=self.host_var, width=20).grid(row=0, column=1, sticky="w")

        ttk.Label(conn_frame, text="端口:").grid(row=0, column=2, sticky="e", padx=(15, 5))
        self.port_var = tk.StringVar(value="110")
        ttk.Entry(conn_frame, textvariable=self.port_var, width=8).grid(row=0, column=3, sticky="w")

        ttk.Label(conn_frame, text="快捷输入:").grid(row=0, column=4, sticky="e", padx=(15, 5))
        self.quick_var = tk.StringVar()
        quick_entry = ttk.Entry(conn_frame, textvariable=self.quick_var, width=30)
        quick_entry.grid(row=0, column=5, sticky="w")
        quick_entry.bind("<Return>", lambda e: self._parse_quick())
        ttk.Button(conn_frame, text="解析", command=self._parse_quick, width=5).grid(row=0, column=6, padx=3)
        ttk.Label(conn_frame, text="格式: 邮箱,密码", foreground="gray", font=("PingFang SC", 10)).grid(row=0, column=7, padx=(5, 0))

        # 第二行：用户名 + 密码
        ttk.Label(conn_frame, text="用户名:").grid(row=1, column=0, sticky="e", padx=(0, 5), pady=(8, 0))
        self.user_var = tk.StringVar(value="odzuujw37565@hylc.de")
        ttk.Entry(conn_frame, textvariable=self.user_var, width=20).grid(row=1, column=1, sticky="w", pady=(8, 0))

        ttk.Label(conn_frame, text="密码:").grid(row=1, column=2, sticky="e", padx=(15, 5), pady=(8, 0))
        self.pass_var = tk.StringVar(value="by767688")
        pwd_entry = ttk.Entry(conn_frame, textvariable=self.pass_var, width=18, show="*")
        pwd_entry.grid(row=1, column=3, sticky="w", pady=(8, 0))

        # 按钮行
        btn_frame = ttk.Frame(conn_frame)
        btn_frame.grid(row=2, column=0, columnspan=8, pady=(10, 0))

        self.btn_connect = ttk.Button(btn_frame, text="📡 连接服务器", command=self._thread_connect)
        self.btn_connect.pack(side="left", padx=(0, 10))

        self.btn_fetch = ttk.Button(btn_frame, text="📥 收取邮件", command=self._thread_fetch_all)
        self.btn_fetch.pack(side="left", padx=(0, 10))

        self.btn_disconnect = ttk.Button(btn_frame, text="🔌 断开连接", command=self._disconnect, state="disabled")
        self.btn_disconnect.pack(side="left", padx=(0, 10))

        self.ssl_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(btn_frame, text="SSL", variable=self.ssl_var).pack(side="left", padx=5)

        self.status_var = tk.StringVar(value="未连接")
        ttk.Label(btn_frame, textvariable=self.status_var, foreground="gray").pack(side="left", padx=(20, 0))

        # ── 邮件列表 + 内容 ──
        paned = ttk.PanedWindow(root, orient="horizontal")
        paned.pack(fill="both", expand=True, padx=10, pady=10)

        # 左侧：邮件列表
        left_frame = ttk.Frame(paned)
        paned.add(left_frame, weight=1)

        list_header = ttk.Frame(left_frame)
        list_header.pack(fill="x")
        ttk.Label(list_header, text="邮件列表", font=("PingFang SC", 12, "bold")).pack(side="left", padx=5, pady=3)
        self.mail_count_var = tk.StringVar()
        ttk.Label(list_header, textvariable=self.mail_count_var, foreground="gray").pack(side="right", padx=5)

        self.mail_listbox = tk.Listbox(left_frame, font=("PingFang SC", 11), selectmode="single",
                                        activestyle="none")
        self.mail_listbox.pack(fill="both", expand=True, padx=5, pady=(0, 5))
        self.mail_listbox.bind("<<ListboxSelect>>", self._on_select_mail)

        # 右侧：邮件内容
        right_frame = ttk.Frame(paned)
        paned.add(right_frame, weight=2)

        self.mail_info = ttk.Label(right_frame, text="← 选择邮件查看详情", foreground="gray",
                                    font=("PingFang SC", 11))
        self.mail_info.pack(fill="x", padx=5, pady=5)

        self.mail_content = scrolledtext.ScrolledText(right_frame, wrap="word", state="disabled",
                                                      font=("PingFang SC", 11))
        self.mail_content.pack(fill="both", expand=True, padx=5, pady=(0, 5))

        # ── 数据存储 ──
        self.pop_conn = None
        self.mails = {}  # {index: {subject, from, date, raw_bytes}}

    # ───── 连接 ─────
    def _thread_connect(self):
        self.btn_connect.configure(state="disabled")
        self.status_var.set("连接中...")
        threading.Thread(target=self._do_connect, daemon=True).start()

    def _do_connect(self):
        try:
            host = self.host_var.get().strip()
            port = int(self.port_var.get().strip())
            username = self.user_var.get().strip()
            password = self.pass_var.get().strip()
            use_ssl = self.ssl_var.get()

            if not all([host, port, username, password]):
                self._show_error("请填写所有连接参数")
                return

            if use_ssl:
                self.pop_conn = poplib.POP3_SSL(host, port, timeout=30)
            else:
                self.pop_conn = poplib.POP3(host, port, timeout=30)

            self.pop_conn.user(username)
            self.pop_conn.pass_(password)

            count, size = self.pop_conn.stat()
            self.root.after(0, lambda: self._on_connected(count, size))
        except Exception as e:
            self.pop_conn = None
            self.root.after(0, lambda: self._on_connect_error(str(e)))
        finally:
            self.root.after(0, lambda: self.btn_connect.configure(state="normal"))

    def _on_connected(self, count, size):
        self.btn_disconnect.configure(state="normal")
        self.status_var.set(f"已连接 - {count} 封邮件, 共 {size} 字节")

    def _on_connect_error(self, err):
        self.status_var.set("连接失败")
        messagebox.showerror("连接失败", err)

    # ───── 断开 ─────
    def _disconnect(self):
        try:
            if self.pop_conn:
                self.pop_conn.quit()
        except Exception:
            pass
        self.pop_conn = None
        self.mails.clear()
        self.mail_listbox.delete(0, "end")
        self.mail_content.configure(state="normal")
        self.mail_content.delete("1.0", "end")
        self.mail_content.configure(state="disabled")
        self.mail_info.configure(text="← 选择邮件查看详情", foreground="gray")
        self.mail_count_var.set("")
        self.btn_disconnect.configure(state="disabled")
        self.status_var.set("已断开")

    # ───── 收取 (自动重连) ─────
    def _thread_fetch_all(self):
        self.btn_fetch.configure(state="disabled")
        self.status_var.set("正在连接并收取...")
        threading.Thread(target=self._do_fetch_all, daemon=True).start()

    def _do_fetch_all(self):
        try:
            host = self.host_var.get().strip()
            port = int(self.port_var.get().strip())
            username = self.user_var.get().strip()
            password = self.pass_var.get().strip()
            use_ssl = self.ssl_var.get()

            if not all([host, port, username, password]):
                self._show_error("请填写所有连接参数")
                return

            # 断开旧连接(如果有)
            try:
                if self.pop_conn:
                    self.pop_conn.quit()
            except Exception:
                pass
            self.pop_conn = None

            # 用当前凭据重新连接
            if use_ssl:
                self.pop_conn = poplib.POP3_SSL(host, port, timeout=30)
            else:
                self.pop_conn = poplib.POP3(host, port, timeout=30)

            self.pop_conn.user(username)
            self.pop_conn.pass_(password)

            count, _ = self.pop_conn.stat()
            self.mails.clear()
            total = count

            for i in range(1, count + 1):
                resp, lines, octets = self.pop_conn.retr(i)
                raw = b"\r\n".join(lines)
                msg = email.message_from_bytes(raw)

                subject = decode_str(msg["Subject"]) or "(无主题)"
                from_addr = decode_str(msg["From"]) or "?"
                date_str = decode_str(msg["Date"]) or "?"
                body = get_mail_body(msg)

                # 尝试格式化日期
                try:
                    dt = parsedate_to_datetime(date_str)
                    date_str = dt.strftime("%Y-%m-%d %H:%M")
                except Exception:
                    pass

                self.mails[i] = {
                    "subject": subject,
                    "from": from_addr,
                    "date": date_str,
                    "body": body,
                    "raw": raw
                }

            self.root.after(0, lambda: self._on_fetch_done(count, total))
        except Exception as e:
            self.root.after(0, lambda: self._show_error(f"收取失败: {e}"))
        finally:
            self.root.after(0, lambda: self.btn_fetch.configure(state="normal"))
            self.root.after(0, lambda: self.status_var.set(f"{count} 封邮件"))

    def _on_fetch_done(self, count, total):
        self.mail_listbox.delete(0, "end")
        for i in sorted(self.mails.keys(), reverse=True):
            m = self.mails[i]
            self.mail_listbox.insert("end", f"#{i} | {m['subject']}")

        self.mail_count_var.set(f"共 {count} 封")
        self.status_var.set(f"已连接 {self.user_var.get()} - {count} 封邮件")
        self.btn_disconnect.configure(state="normal")

    # ───── 选中邮件 ─────
    def _on_select_mail(self, event):
        sel = self.mail_listbox.curselection()
        if not sel:
            return
        text = self.mail_listbox.get(sel[0])
        idx = int(text.split("|")[0].replace("#", "").strip())
        m = self.mails.get(idx)
        if not m:
            return

        self.mail_info.configure(
            text=f"发件人: {m['from']}  |  日期: {m['date']}  |  主题: {m['subject']}",
            foreground="black"
        )

        self.mail_content.configure(state="normal")
        self.mail_content.delete("1.0", "end")
        self.mail_content.insert("end", f"发件人: {m['from']}\n")
        self.mail_content.insert("end", f"日期: {m['date']}\n")
        self.mail_content.insert("end", f"主题: {m['subject']}\n")
        self.mail_content.insert("end", f"{'─' * 60}\n\n")
        self.mail_content.insert("end", m["body"])
        self.mail_content.configure(state="disabled")

    # ───── 快捷输入解析 ─────
    def _parse_quick(self):
        text = self.quick_var.get().strip()
        if not text:
            return
        # 支持 邮箱,密码 或 邮箱，密码
        parts = text.replace("，", ",").split(",")
        if len(parts) >= 2:
            self.user_var.set(parts[0].strip())
            self.pass_var.set(parts[1].strip())
            self.status_var.set(f"已填入: {parts[0].strip()}")

    # ───── 工具方法 ─────
    def _show_error(self, msg):
        self.root.after(0, lambda: messagebox.showerror("错误", msg))

def main():
    root = tk.Tk()
    POP3ClientApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()
