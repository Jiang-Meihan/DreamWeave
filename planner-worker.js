importScripts('./runtime/pyodide.js');
const engine=(async()=>{
 const py=await loadPyodide({indexURL:new URL('./runtime/',location.href).href});
 await py.loadPackage('numpy');
 const zip=await fetch('./engine.zip?v=ef4efb9');
 if(!zip.ok)throw Error('Planner data unavailable');
 py.unpackArchive(await zip.arrayBuffer(),'zip');
 py.runPython("import sys,os; sys.path.insert(0,os.getcwd()); import engine,json");
 return py;
})();
onmessage=async({data:{id,url,body}})=>{
 try{
 const py=await engine;
 py.globals.set('payload',body||new URL(url,location.href).searchParams.get('date')||'');
 const result=JSON.parse(py.runPython(body?'engine.invoke(payload)':'json.dumps(engine.classify_visit_date(payload))'));
 postMessage({id,result});
 }catch(e){postMessage({id,error:e.message})}
};
