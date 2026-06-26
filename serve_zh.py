"""GTA6 中文版镜像服务器 — http://localhost:8001"""
import subprocess
import sys
subprocess.run([sys.executable, 'serve.py', 'zh'])
