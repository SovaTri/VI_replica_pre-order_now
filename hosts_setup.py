"""
离线加固脚本 — 配置hosts文件实现完全离线浏览
运行后: 所有rockstargames.com请求→127.0.0.1→本地服务器
"""
import os, sys, subprocess

HOSTS_PATH = r"C:\Windows\System32\drivers\etc\hosts"
ENTRY = "127.0.0.1 www.rockstargames.com media-rockstargames-com.akamaized.net videos.rockstargames.com"

def setup_hosts():
    """添加hosts条目，将R星域名指向本地"""
    if not os.path.exists(HOSTS_PATH):
        print("ERROR: hosts文件未找到，请以管理员身份运行")
        return False
    
    with open(HOSTS_PATH, 'r', encoding='utf-8') as f:
        content = f.read()
    
    if 'www.rockstargames.com' in content:
        print("hosts已配置 ✅")
        return True
    
    try:
        with open(HOSTS_PATH, 'a', encoding='utf-8') as f:
            f.write(f'\n# GTA6 Offline Mirror\n{ENTRY}\n')
        print(f"已添加: {ENTRY}")
        print("hosts配置完成 ✅")
        return True
    except PermissionError:
        print("ERROR: 权限不足，请右键以管理员身份运行")
        return False

def remove_hosts():
    """移除hosts条目"""
    if not os.path.exists(HOSTS_PATH):
        return
    with open(HOSTS_PATH, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    new_lines = [l for l in lines if 'rockstargames.com' not in l and 'akamaized.net' not in l and 'videos.rockstargames.com' not in l]
    if len(new_lines) != len(lines):
        with open(HOSTS_PATH, 'w', encoding='utf-8') as f:
            f.writelines(new_lines)
        print("hosts条目已移除")

if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'remove':
        remove_hosts()
    else:
        print("GTA6 离线加固")
        print("=" * 40)
        print("这会将 rockstargames.com 指向 127.0.0.1")
        print("配合serve.py使用，实现完全离线浏览")
        print()
        setup_hosts()
        print()
        print("然后访问: http://www.rockstargames.com:7000/VI")
        print("（或直接用 http://localhost:7000）")
