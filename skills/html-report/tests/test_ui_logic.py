"""Run actual template JS functions offline using a minimal DOM stub (not a browser)."""
import importlib.util
import json
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("node"), "Node.js optional for JS logic checks")
class UIJS(unittest.TestCase):
    def test_all_renderers_and_global_search(self):
        spec=importlib.util.spec_from_file_location("ui_generator",ROOT/"scripts/generate.py")
        g=importlib.util.module_from_spec(spec);spec.loader.exec_module(g)
        data=g.prepare(g.read_json(ROOT/"examples/report.json"),demo=True)
        html=g.html_text(data)
        source=re.search(r"<script>(.*?)</script>",html,re.S).group(1)
        stub=r'''
const vm=require("node:vm"), assert=require("node:assert/strict");
const data=__DATA__;
const elements=new Map();
function el(sel){if(!elements.has(sel)){elements.set(sel,{innerHTML:"",textContent:"",value:"",dataset:{},setAttribute(){},append(){},addEventListener(){}})}return elements.get(sel)}
el("#report-data").textContent=JSON.stringify(data);
const context=vm.createContext({document:{getElementById:id=>el("#"+id),querySelector:el,querySelectorAll:()=>[],createElement:()=>({dataset:{},setAttribute(){}})},console,window:{}});
vm.runInContext(__SOURCE__,context);
for(const [tab,name] of Object.entries({overview:"Mục tiêu sản phẩm",competitors:"Phân tích đối thủ",features:"Danh sách tính năng",flows:"User flow",screens:"PRD theo màn hình",analytics:"Firebase Analytics",estimates:"Backlog",resources:"Tài nguyên"})){
 const html=vm.runInContext("renderers["+JSON.stringify(tab)+"]()",context);
 assert.ok(html.includes(name),tab);
}
assert.ok(vm.runInContext("flows().includes('<svg')",context));
assert.ok(vm.runInContext("flows().includes('Lưu thành công?')",context));
assert.ok(vm.runInContext("analytics().includes('canvas_first_stroke')",context));
assert.ok(vm.runInContext("estimates().includes('Backend')",context));
assert.equal(vm.runInContext("query='canvas_first_stroke';searchMatches()[0].item.eventName",context),"canvas_first_stroke");
assert.equal(vm.runInContext("filter='observed';searchMatches().length",context),0);
assert.equal(vm.runInContext("E('<img>')",context),"&lt;img&gt;");
'''
        with tempfile.TemporaryDirectory() as tmp:
            path=pathlib.Path(tmp)/"unit.js"
            path.write_text(stub.replace("__DATA__",json.dumps(data,ensure_ascii=False)).replace("__SOURCE__",json.dumps(source,ensure_ascii=False)),encoding="utf-8")
            result=subprocess.run([shutil.which("node"),str(path)],capture_output=True,text=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stderr)
