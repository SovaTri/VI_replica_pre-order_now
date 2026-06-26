"""预处理HTML：剥离React Hydration，注入修复代码，然后服务器直接服务静态文件"""
import re, os

INJECT = '''<style>._2qmne33{opacity:0!important;pointer-events:none!important}</style>
<div id="gta6-diag" style="position:fixed;bottom:10px;right:10px;z-index:999999;background:rgba(0,0,0,0.85);color:#0f0;font:11px monospace;padding:10px 14px;border-radius:6px;max-width:420px;border:1px solid #333;pointer-events:auto;">
<div id="gta6-diag-msg">Loading...</div>
<button onclick="this.parentElement.remove()" style="margin-top:6px;padding:4px 10px;font:10px monospace;background:#333;color:#fff;border:1px solid #555;">Close</button>
</div>
<script>
(function(){
var diag=document.getElementById("gta6-diag-msg"),lines=[];
function log(m,c){lines.push("<span class=\\""+(c||"")+"\\">"+m+"</span>");diag.innerHTML=lines.join("<br>")}
log("GTA6 Mirror - NO REACT HYDRATION");
setTimeout(function(){var m=document.querySelector("._2qmne33");log("2s mask: "+(m?"EXISTS dl="+m.getAttribute("data-loading"):"GONE"));log("shards: "+document.querySelectorAll("[class*=shard],[src*=shard]").length);log("lazy imgs: "+document.querySelectorAll("img[loading=lazy]").length)},2000);
setTimeout(function(){var m=document.querySelector("._2qmne33");log("6s mask: "+(m?"EXISTS dl="+m.getAttribute("data-loading"):"GONE"))},6000);
var obs=new MutationObserver(function(ms){ms.forEach(function(m){m.addedNodes.forEach(function(n){if(n.nodeType===1){if(n.tagName==="IMG"&&n.loading==="lazy")n.loading="eager";if(n.querySelectorAll)n.querySelectorAll("img[loading=lazy]").forEach(function(i){i.loading="eager"})}})})});
obs.observe(document.documentElement,{childList:true,subtree:true,attributes:true,attributeFilter:["loading"]});
document.addEventListener("click",function(e){var a=e.target.closest("a");if(!a)return;var h=a.getAttribute("href");if(!h)return;if(h.indexOf("rockstargames.com/VI")!==-1||h.indexOf("/VI/")===0||h.indexOf("/VI")===0){if(h.indexOf("socialclub")!==-1||h.indexOf("store.")!==-1||h.indexOf("youtube")!==-1)return;e.preventDefault();var t=h.replace(/^https?:\\/\\/www\\.rockstargames\\.com/g,"");if(!t.startsWith("/"))t="/"+t;location.href=t}},true);
var oe=console.error;console.error=function(){var m=arguments[0];if(typeof m==="string"&&(m.indexOf("Hydration")!==-1||m.indexOf("418")!==-1||m.indexOf("423")!==-1))return;oe.apply(console,arguments)};
})();
</script>'''

for loc in ['en', 'zh']:
    path = f'archive/{loc}/VI/index.html'
    with open(path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # 剥离 React Hydration
    content = content.replace('self.__next_f', 'self.__NOPE_F')
    content = content.replace('self.__next_s', 'self.__NOPE_S')
    # 移除 _R_ script
    content = re.sub(r'<script\s[^>]*\bid\s*=\s*["\']_R_["\'][^>]*/?>', '<!-- _R_ removed -->', content)
    # 移除 navigation-reset
    content = re.sub(r'<script[^>]*\bid\s*=\s*["\']navigation-reset["\'][^>]*>.*?</script>', '', content, flags=re.DOTALL)
    
    # 路径重写
    content = content.replace('https://www.rockstargames.com/VI/', '/VI/')
    content = content.replace('https://www.rockstargames.com/VI', '/VI')
    
    # 注入修复
    if '</body>' in content:
        content = content.replace('</body>', INJECT + '\n</body>')
    else:
        content += INJECT
    
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)
    
    # Verify
    nope = content.count('self.__NOPE_F')
    nf = content.count('self.__next_f')
    print(f'{loc}: __NOPE_F={nope} __next_f={nf} injected={True} size={len(content)}')

print('Done! Hydration stripped from HTML files.')
