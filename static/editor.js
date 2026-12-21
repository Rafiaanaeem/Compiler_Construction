let editor = null, showingCpp = false, cpp = "", source = "", filename = "main.syn", theme = "dark";
const fallback = document.getElementById("fallback");
const output = document.getElementById("output");
const runButton = document.getElementById("run");
const tab = document.getElementById("tab");
const status = document.getElementById("status");
function loadMonaco() {
  require.config({paths:{vs:"https://cdn.jsdelivr.net/npm/monaco-editor@0.52.2/min/vs"}});
  require(["vs/editor/editor.main"], function () {
    monaco.languages.register({id:"synora"});
    monaco.languages.setMonarchTokensProvider("synora", {
      keywords:["begin","finish","make","set","whole","decimal","text","flag","show","ask","when","do","otherwise","while","repeat","times","stop","function","return","true","false"],
      tokenizer:{root:[[/\/\/.*$/, "comment"], [/"([^"\\]|\\.)*"/,"string"], [/\b\d+(\.\d+)?\b/,"number"], [/\b[a-zA-Z_]\w*\b/,{cases:{"@keywords":"keyword","@default":"identifier"}}], [/[=+\-*\/%<>!]+/,"operator"]]}
    });
    const el = document.getElementById("editor");
    el.style.display = "block";
    editor = monaco.editor.create(el,{value:fallback.value,language:"synora",theme:theme==="dark"?"vs-dark":"vs",automaticLayout:true,fontSize:15,minimap:{enabled:false}});
    fallback.style.display = "none";
  }, function(){ status.textContent = "SYNORA • Basic editor (offline)"; });
}
function getCode(){return editor ? editor.getValue() : fallback.value;}
function setCode(value, language, readOnly){
  if(editor){editor.setValue(value); monaco.editor.setModelLanguage(editor.getModel(),language); editor.updateOptions({readOnly});}
  else{fallback.value=value; fallback.readOnly=readOnly;}
}
function selectFile(cppMode){
  if(cppMode===showingCpp)return;
  if(!showingCpp)source=getCode();
  showingCpp=cppMode;
  setCode(cppMode?cpp:source,cppMode?"cpp":"synora",cppMode);
  tab.textContent=cppMode?"generated.cpp":filename;
  document.querySelectorAll(".file").forEach(el=>el.classList.remove("active"));
  document.getElementById(cppMode?"cpp-file":"syn-file").classList.add("active");
  runButton.disabled=cppMode;
}
document.getElementById("cpp-file").onclick=()=>selectFile(true);
document.getElementById("syn-file").onclick=()=>selectFile(false);
const stopButton = document.getElementById("stop");
const input = document.getElementById("stdin");
const inputRow = document.getElementById("terminal-input");
const terminal = document.getElementById("terminal");
let socket = null, running = false;
function append(text){output.textContent += text; terminal.scrollTop = terminal.scrollHeight;}
function enableInput(enabled){
  inputRow.hidden = !enabled;
  input.disabled = !enabled;
  if(enabled){input.value=""; input.focus(); terminal.scrollTop=terminal.scrollHeight;}
}
function finish(){
  running=false; enableInput(false); stopButton.disabled=true;
  runButton.disabled=showingCpp;
}
document.getElementById("clear").onclick=()=>{output.textContent="";};
input.addEventListener("keydown",event=>{
  if(event.key!=="Enter" || !running || !socket || socket.readyState!==WebSocket.OPEN)return;
  event.preventDefault();
  const value=input.value;
  if(value.length>4096)return;
  socket.send(JSON.stringify({type:"input",text:value}));
  append(value+"\n"); input.value="";
});
terminal.addEventListener("click",()=>{if(running && !inputRow.hidden && !window.getSelection().toString())input.focus();});
stopButton.onclick=()=>{
  if(socket && socket.readyState===WebSocket.OPEN)socket.send(JSON.stringify({type:"stop"}));
  else if(socket)socket.close();
  stopButton.disabled=true; enableInput(false);
};
runButton.onclick=()=>{
  if(showingCpp || socket)return;
  const code=getCode();
  if(!code.trim()){output.textContent="Enter SYNORA code first.\n";return;}
  output.textContent=""; cpp=""; document.getElementById("download").disabled=true; runButton.disabled=true; stopButton.disabled=false;
  status.textContent="SYNORA • Compiling";
  const protocol=location.protocol==="https:"?"wss:":"ws:";
  const current=new WebSocket(protocol+"//"+location.host+"/terminal");
  socket=current;
  current.onopen=()=>current.send(JSON.stringify({code}));
  current.onmessage=event=>{
    const data=JSON.parse(event.data);
    if(data.type==="status")status.textContent="SYNORA • "+data.text;
    if(data.type==="compiled"){
      cpp=data.cpp||""; document.getElementById("download").disabled=!cpp; append(data.log||"");
      if(!data.success)status.textContent="SYNORA • Compilation failed";
    }
    if(data.type==="running"){
      running=true; status.textContent="SYNORA • Running — type input in terminal";
      append("\n========== PROGRAM TERMINAL ==========\n"); enableInput(true);
    }
    if(data.type==="output")append(data.text);
    if(data.type==="error"){append("\n"+data.text+"\n");status.textContent="SYNORA • Error";}
    if(data.type==="done"){
      status.textContent="SYNORA • "+data.text;
      append("\n["+data.text+"]\n"); finish(); current.close();
    }
  };
  current.onerror=()=>{append("\nConnection error. Check the server.\n");status.textContent="SYNORA • Connection error";};
  current.onclose=()=>{if(socket===current){socket=null;finish();}};
};

// Theme switch: keep Monaco and the surrounding interface in sync.
function applyTheme(value){
  theme=value;
  document.documentElement.dataset.theme=value;
  document.getElementById("theme").textContent=value==="dark"?"Light mode":"Dark mode";
  if(editor) monaco.editor.setTheme(value==="dark"?"vs-dark":"vs");
  try{localStorage.setItem("synora-theme",value);}catch(e){}
}
try{applyTheme(localStorage.getItem("synora-theme")==="light"?"light":"dark");}catch(e){applyTheme("dark");}
document.getElementById("theme").onclick=()=>applyTheme(theme==="dark"?"light":"dark");

// Save the current source, even when the generated C++ tab is open.
function downloadFile(name,content){
  const url=URL.createObjectURL(new Blob([content],{type:"text/plain;charset=utf-8"}));
  const a=document.createElement("a"); a.href=url; a.download=name;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function sourceCode(){return showingCpp?source:getCode();}
document.getElementById("save").onclick=()=>downloadFile(filename,sourceCode());
document.getElementById("download").onclick=()=>{if(cpp)downloadFile("generated.cpp",cpp);};
const picker=document.getElementById("file-picker");
document.getElementById("open").onclick=()=>picker.click();
picker.onchange=async()=>{
  const file=picker.files[0]; if(!file)return;
  try{
    if(!file.name.toLowerCase().endsWith(".syn"))throw new Error("Select a .syn file.");
    if(file.size>50000)throw new Error("File exceeds the 50 KB limit.");
    const value=await file.text();
    if(!confirm("Replace the current SYNORA source with "+file.name+"?"))return;
    if(showingCpp)selectFile(false);
    filename=file.name; source=value; setCode(value,"synora",false);
    tab.textContent=filename; document.getElementById("syn-file").textContent="▤ "+filename;
    status.textContent="SYNORA • Opened "+filename;
  }catch(e){alert(e.message);}finally{picker.value="";}
};
document.addEventListener("keydown",e=>{
  if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="s"){e.preventDefault();document.getElementById("save").click();}
  if((e.ctrlKey||e.metaKey)&&e.key==="Enter"){e.preventDefault();if(!runButton.disabled)runButton.click();}
});
// Resize the terminal by dragging its top edge or using arrow keys.
const resize=document.getElementById("resize");
function setTerminalHeight(height){
  const workspace=document.querySelector(".workspace");
  const max=Math.max(90,workspace.clientHeight-150);
  terminal.style.height=Math.max(90,Math.min(max,height))+"px";
  terminal.style.flex="0 0 auto";
}
resize.addEventListener("pointerdown",e=>{
  e.preventDefault(); resize.setPointerCapture(e.pointerId);
  const start=e.clientY, height=terminal.getBoundingClientRect().height;
  const move=ev=>setTerminalHeight(height+start-ev.clientY);
  const end=()=>{resize.removeEventListener("pointermove",move);resize.removeEventListener("pointerup",end);resize.removeEventListener("pointercancel",end);};
  resize.addEventListener("pointermove",move);resize.addEventListener("pointerup",end);resize.addEventListener("pointercancel",end);
});
resize.addEventListener("keydown",e=>{
  if(e.key==="ArrowUp"||e.key==="ArrowDown"){e.preventDefault();setTerminalHeight(terminal.clientHeight+(e.key==="ArrowUp"?30:-30));}
});
