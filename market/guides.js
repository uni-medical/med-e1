  // Plugin guides share the market router, translations, and copy controls.
  function bi(en, zh) { return state.lang === "en" ? en : zh; }
  function stage(id, en, zh) { return `<h2 class="stage" id="${id}">${bi(en, zh)}</h2>`; }
  function snippet(value) {
    return `<pre><code>${esc(typeof value === "string" ? value : JSON.stringify(value, null, 2))}</code></pre>`;
  }
  function linked(ids) {
    return ids.map(id => `<a href="#${esc(id)}">${esc(id)} ↗</a>`).join(" ");
  }
  function dependencyView(p) {
    let list = [];
    function group(label, ids) {
      if (ids.length) list.push(`<dt>${label}</dt><dd>${linked(ids)}</dd>`);
    }
    const deps = p.dependencies;
    group(bi("Required","必需"), deps.required);
    group(bi("Also required by these plugins","间接依赖"),
      p.install.plugins.filter(id => id !== p.id && !deps.required.includes(id)));
    if (p.source) {
      group(bi("Choose a reader for your task","按任务选择读取工具"),
        state.site.plugins.filter(q => q.kind === "tool" && q.tools.some(t => deps.tools.includes(t.name))).map(q => q.id));
    }
    group(bi("Optional","可选"), p.install.optional.map(x => x.id));
    let hint = "";
    if (p.id === "medref") group(bi("Reader in this example","示例使用的工具"), ["medical-calculator"]);
    if (p.id === "medref") hint = bi("Python 3.10+ and SQLite FTS5. Add the tool and source you plan to use.","需要 Python 3.10+ 和 SQLite FTS5。请按任务选配工具和数据源。");
    if (p.id === "get-reference") hint = bi("For a local ID, enable the source named before the colon. For example, medlineplus:2 uses ","本地编号的冒号前缀就是需要启用的数据源。例如 medlineplus:2 需要 ") + linked(["medlineplus"]);
    if (p.service_image) hint = bi("Use a running UpToDate MCP endpoint or start the image with Docker.","可连接现有的 UpToDate MCP 服务，或用 Docker 启动镜像。");
    if (p.install.choose.length) hint = bi("Pick one source to begin. ","先任选一个数据源。") + '<span id="selected-source"></span>';
    return `<dl class="guide-list">${list.join("")}</dl>` + (hint ? `<p>${hint}</p>` : "");
  }

  function resourceView(p) {
    const data = state.site.resources, docker = !!p.service_image;
    const heading = stage("resources","Resources","资源");
    // UpToDate cgroup v2 snapshots at tools/list readiness and after one utd_search.
    const sample = docker ? {
      total: [2622.479, 263536640 / 1048576, 7550000000],
      base: [2562.050, 258314240 / 1048576, null]
    } : data.samples[p.id];
    const unknown = bi("Not measured","未测");
    if (!sample) return heading + unknown;
    const labels = [bi("CPU time","CPU 时间"), docker ? bi("Container memory","容器内存") : bi("Peak RSS","峰值内存 RSS"), bi("Disk","磁盘"), "GPU"];
    const total = bi("Total","总量"), extra = bi("Added","增量");
    function format(v,i) {
      if (v == null) return unknown;
      const n = Math.abs(v);
      return (v < 0 ? "−" : "") + (i === 0 ? n.toFixed(1) + " ms" : i === 1 ? n.toFixed(2) + " MiB" :
        n >= 1e9 ? (n / 1e9).toFixed(2) + " GB" : n >= 1e6 ? (n / 1e6).toFixed(2) + " MB" : num(n) + " B");
    }
    const rows = labels.map((label,i) => {
      const t = sample.total[i], delta = sample.base[i] == null ? null : t - sample.base[i];
      if (i === 3) return `<div class="metric"><strong>GPU</strong><span>${bi("No GPU used in this test","本次测试未使用 GPU")}</span></div>`;
      const scale = Math.max(t, Math.abs(delta), 1);
      const bars = [t,delta].map((n,j) => `<div class="measure"><span>${j ? extra : total}</span>
        <span class="meter"><i style="width:${100*Math.abs(n)/scale}%"></i></span><b>${format(n,i)}</b></div>`).join("");
      return `<div class="metric"><strong>${label}</strong><div>${bars}</div></div>`;
    }).join("");
    const scope = docker ? bi(
      "Total through the first query. Added since the container became ready.",
      "总量计至首次查询完成，增量从容器就绪时算起。") :
      bi("Total includes local dependencies. Added compares startup with the same dependencies already present.",
         "总量包括本地依赖。增量为启用此插件与仅启用相同依赖时的启动开销之差。");
    const notes = docker ? bi(
      "One local Docker run. Measured cgroup CPU usage and memory.current at tools/list and after utd_search (asthma, limit 3). Disk shows Docker’s reported image size. Cache state uncontrolled.",
      "本地 Docker 单次运行。在 tools/list 就绪和 utd_search（asthma，limit 3）后读取 cgroup CPU 用时和 memory.current。磁盘为 Docker 报告的镜像大小。未控制缓存。") :
      bi("One Python worker per run. Median of three fresh starts assembling medref and rebuilding the index. OS cache uncontrolled. Disk includes plugin files, local packs and the merged index. Bars show magnitudes. Small negative differences reflect noise. Excludes dsh, models, remote services, external files and queries.",
         "每次新建一个 Python 进程，组装 medref 并重建索引，取三次启动的中位数。未清理系统缓存。磁盘含插件文件、本地数据包和合并索引。条长表示差值的绝对大小，微小负差可能来自测量波动。不含 dsh、模型、外部服务、另备文件及查询。") +
      (p.install.choose.length ? bi(" Tested with MedlinePlus."," 测试选用 MedlinePlus。") : "") +
      (p.skills ? bi(" Only local dependencies and skill files are counted."," 技能只计本地依赖和技能文件。") : "");
    return heading + `<div class="panel"><div class="measure-title">${scope}</div>${rows}
      <details class="method"><summary>${bi("Measurement setup","测量条件")} · ${esc(data.system)} · ${docker ? "Docker" : "Python "+esc(data.python)}</summary>
      <p>${esc(data.processor)} · ${esc(data.machine)}</p>${notes}</details></div>`;
  }

  function credentialView(p) {
    const enabled = id => p.install.plugins.includes(id) || p.install.optional.some(o => o.id === id);
    const cards = [];
    function key(service, name, url, steps) {
      cards.push(`<div class="panel"><strong>${service}</strong> · ${bi("Optional for the plugin","插件可选")}
        <p><a href="${url}">${bi("Get a key","申请密钥")} ↗</a> · ${steps}</p>
        ${snippet("read -rsp '"+name+": ' "+name+" && export "+name+"\necho")}</div>`);
    }
    if (enabled("pubmed")) key("NCBI · PubMed", "NCBI_API_KEY", "https://www.ncbi.nlm.nih.gov/datasets/docs/v2/api/api-keys/",
      bi("Sign in to NCBI. Open Account Settings → API Key Management → Create API Key. Used for NCBI requests.",
         "登录 NCBI，在 Account Settings → API Key Management 中点击 Create API Key。仅在请求 NCBI 时使用。"));
    if (enabled("openfda")) key("openFDA", "OPENFDA_API_KEY", "https://open.fda.gov/apis/authentication/",
      bi("Select Get your API key and register with your email for FDA label and recall queries.",
         "点击 Get your API key，用邮箱注册。用于 FDA 药品标签和召回查询。"));
    return cards.length ? stage("credentials","Credentials","服务凭证") +
      `<p>${bi("Run in Bash on the medref host before starting the service. Paste the key at the hidden prompt. Restart an existing service to reload it.",
      "在运行 medref 的主机上用 Bash 执行命令，在隐藏输入提示中粘贴密钥。随后启动或重启服务。")}</p>` + cards.join("") : "";
  }

  function selectedSource(p) {
    return p.install.choose.find(id => (selections.get(p.id) || []).includes(id)) || "medlineplus";
  }
  function usageView(p) {
    const title = stage("usage","Usage","使用场景");
    let text;
    if (p.skills) text = tr("task_"+p.id) + " " + bi("Provide the available facts and desired format. Follow the skill files in order, then check the draft against the input.","提供已知事实和所需格式，按技能文件顺序执行，再将草稿与原始信息逐项核对。");
    else if (p.id === "medref") text = bi("Use one shared service for local retrieval and lookups. A tool sends a structured request and receives the results from enabled sources.","本地检索与查询可共用一个服务。工具传入结构化参数，medref 从已启用的数据源返回结果。");
    else if (state.site.examples.index[p.id] || p.install.choose.length) {
      const name = p.source ? trMap("topics",p.id,p.title) : bi("the selected collection","所选数据源");
      text = bi("To find records in "+name+", pass keywords and a source filter. Check the title before using the returned ID to read the relevant section.",
         "需要检索「"+name+"」时，传入关键词和数据源标识。先核对命中标题，再用返回的编号读取相关章节。");
    } else if (p.id === "get-reference") text = bi("Use a search result ID or PMID to retrieve a specific document. Add a section name to narrow the response.","已有搜索结果编号或 PMID 时，用它读取文档。指定章节名称可以缩小返回范围。");
    else if (p.id === "europepmc") text = tr("europeHint");
    else text = captureText(state.site.examples.captures[p.id].tool)[1];
    return title + `<p>${esc(text)}</p><div id="usage-prompt"></div>`;
  }
  function interfaceView(p) {
    const tools = p.source ? p.dependencies.tools : [];
    if (p.kind === "tool") {
      const fields = p.id === "get-reference" ? ["id","title","kind","sections_total"] :
        p.id === "search-medical-references" ? ["id","title","source"] :
        Object.keys(state.site.examples.captures[p.id].result);
      return `<p>${bi("Example response fields","示例返回字段")} · ${fields.map(f=>"<code>"+esc(f)+"</code>").join(" ")}</p>`;
    }
    if (!tools.length) return "";
    return `<div class="reader-list">${tools.map(name => {
      const owner = state.site.plugins.find(x => x.kind === "tool" && x.tools.some(t => t.name === name));
      return owner ? `<a href="#${owner.id}.reference"><code>${esc(name)}</code> ↗</a>` : esc(name);
    }).join("")}</div>`;
  }

  function captureText(tool) {
    return {
      medical_calculator: [bi("How does the CURB-65 score change when the BUN result arrives?","拿到血尿素氮（BUN）结果后，如何确定 CURB-65 评分？"),
        bi("For a clinical score, enter only the findings you have. Check the missing items and the possible range, then recalculate when the lab result arrives.","计算临床评分时，先输入已知信息，核对缺失项和可能的分数范围。化验结果回报后，补全数据再计算。")],
      loinc_lookup: [bi("Which lab test matches LOINC 4548-4?","LOINC 4548-4 对应哪个检验项目？"),
        bi("Look up a lab code or test name and compare the standardized long name before mapping fields.","用检验编码或项目名查找标准全称，核对后再映射字段。")],
      clinvar_lookup: [bi("Which BRCA1 variant appears first in this snapshot?","这份快照中首条 BRCA1 变异的编号是什么？"),
        bi("Filter by gene or variant. Match the identifier and HGVS notation before reading the record.","按基因或变异筛选，核对编号和 HGVS 表达后再查阅记录。")],
      drug_profile: [bi("Which RxNorm identifier is returned for metformin?","metformin 对应的 RxNorm 编号是什么？"),
        bi("Look up a drug name to compare source records. Use the source prefix to distinguish database IDs.","按药名检索并比较多源记录，利用前缀区分各数据库的条目编号。")],
      drug_recall: [bi("Find one recall number in the metformin results.","在 metformin 检索结果中找一条召回编号。"),
        bi("Search enforcement records by product name. Use the recall number to locate a particular report.","按产品名查找召回记录，利用召回编号定位具体报告。")],
      osteopathic_terminology: [bi("Which glossary entry matches “sacral torsion”?","术语表中哪一条与 sacral torsion 匹配？"),
        bi("Enter a phrase from an osteopathic note and compare the matching terms with the glossary.","输入整骨医学记录中的短语，对照术语表核对规范名称。")],
      pubmed_search: [bi("Find an asthma paper and its PMID.","检索一篇关于 asthma 的论文并核对 PMID。"),
        bi("Search with keywords and filters. Check the title and use the PMID to open a paper.","按关键词和筛选条件检索文献，核对标题后用 PMID 读取论文。")],
      _europepmc_search: [bi("Which PMID did the Europe PMC fallback return for asthma?","使用 Europe PMC 备用检索查询 asthma，返回了哪个 PMID？"), tr("europeHint")],
      mcp__utd__utd_search: [bi("Find a topic ID for an asthma review.","查找一篇 asthma 综述的主题编号。"),
        bi("Search the MCP server with a phrase and pass the topic ID to utd_read to select an outline or section.","用短语查询 MCP 服务，把主题编号交给 utd_read 以选择大纲或章节。")]
    }[tool];
  }

  // Both plugin pages replay the same two recorded /calculate requests.
  function curb65Prompt() {
    const calls = state.site.examples.captures;
    const before = JSON.stringify(calls.medref.args);
    const bun = calls["medical-calculator"].args.inputs.bun_mg_dl;
    return bi(`For this fictional pneumonia case, call medical_calculator with ${before}. Report the range and missing input. Add bun_mg_dl=${bun} to inputs and call again. Explain the unit conversion and each point.`,
      `模拟肺炎病例。调用 medical_calculator，参数为 ${before}。报告评分范围和缺失项。再在 inputs 中补入 bun_mg_dl=${bun}，重新调用并解释单位换算和每一分的依据。`);
  }

// Use the two captured point breakdowns. A pending finding has no confirmed point value.
  function curb65Table(pending, complete) {
    const i = pending.args.inputs;
    const urea = complete?.result.points["urea_mmol_l (from BUN mg/dL)"];
    const items = [
      [bi("New confusion","新发意识混乱"), i.confusion ? bi("Yes","有") : bi("No","无"), "confusion"],
      [bi("Urea","尿素"), complete ? urea+" mmol/L" : bi("Pending","待回报"), "urea > 7 mmol/L"],
      [bi("Respiratory rate","呼吸频率"), i.respiratory_rate+bi("/min"," 次/分"), "respiratory rate >= 30"],
      [bi("Blood pressure","血压"), i.systolic_bp+"/"+i.diastolic_bp+" mmHg", "blood pressure low"],
      [bi("Age","年龄"), i.age_years+bi(" years"," 岁"), "age >= 65"]
    ];
    const range = pending.result.possible_score_range.join("–");
    const rows = items.map(([name, value, key]) => {
      const changed = key === "urea > 7 mmol/L";
      const before = changed ? "0–1" : pending.result.points[key] || 0;
      return `<tr${changed ? ' class="lab"' : ""}><th scope="row">${esc(name)} <span>${esc(value)}</span></th>
        <td>${esc(before)}</td>${complete ? "<td>"+esc(complete.result.points[key] || 0)+"</td>" : ""}</tr>`;
    });
    return `<table class="curb65">
      <thead><tr><th scope="col">CURB-65</th><th scope="col">${complete ? bi("Before","化验前") : bi("Points","分值")}</th>
      ${complete ? '<th scope="col">'+bi("After","化验后")+'</th>' : ""}</tr></thead>
      <tbody>${rows.join("")}</tbody>
      <tfoot><tr><th scope="row">${bi("Total","总分")}</th><td>${esc(range)}</td>
      ${complete ? "<td>"+esc(complete.result.curb65_score)+"</td>" : ""}</tr></tfoot></table>`;
  }

  function walkthrough(p) {
    const data = state.site.examples, nodes = [];
    const read = bi("Read record","读取条目"), find = bi("Search","检索"), check = bi("Verify","核验结果");
    let question, outcome, title, source = p;
    // A node's parent determines both its incoming edge and the path highlighted in either view.
    function add(label, text, fields = {}, parent = nodes.length-1) {
      nodes.push({label, text, parent, ...fields});
    }
    function start(q) {
      question = q;
      add(bi("Question","问题"),q);
    }
    if (p.id === "drugbank") {
      const {metformin:m, aspirin:a, refine:r} = data.drugbank;
      start(bi("Which DrugBank entry matches metformin? Or try finding Acetylsalicylic acid with the keyword aspirin.",
        "Metformin 对应哪个 DrugBank 条目？也可以试试用 aspirin 查找 Acetylsalicylic acid。"));
      const search = (x, result=x.hit) => ({tool:"search_medical_references", args:x.input, result});
      const doc = x => ({tool:"get_reference", args:x.args, result:x.doc});
      outcome = m.doc.title+" · "+m.doc.id;
      add("Metformin",bi("The first title matches. Use its ID to read the record.","首条标题与目标一致，用编号读取条目。"),search(m),0);
      add(read,bi("Compare the title and ID with the search hit.","对照搜索命中，检查标题和编号。"),doc(m));
      add(check,outcome);
      add("Aspirin",bi("The first hit is Nitroaspirin. It is not the requested title. Expand the search to eight hits.","首条命中 Nitroaspirin，与目标名称不符。将检索上限扩大到 8 条。"),search(a),0);
      add(bi("More hits","扩大检索"),bi("Three hits are shown. Which title matches Acetylsalicylic acid?","下列三条命中中，哪一条对应 Acetylsalicylic acid？"),{...search(r,data.aspirin), choices:data.aspirin, correct:r.hit.id});
      add(read,bi("Read the matching record and compare the identifiers.","读取所选条目，对照检索编号。"),doc(r));
      add(check,r.doc.title+" · "+r.doc.id);
    } else if (p.id === "medical-calculator" || p.id === "medref") {
      const pending = data.captures.medref, complete = data.captures["medical-calculator"];
      const {age_years:age, respiratory_rate:rr, systolic_bp:sbp, diastolic_bp:dbp} = pending.args.inputs;
      const bun = complete.args.inputs.bun_mg_dl;
      const [low, high] = pending.result.possible_score_range;
      const range = low+"–"+high, score = complete.result.curb65_score;
      const urea = complete.result.points["urea_mmol_l (from BUN mg/dL)"];
      title = bi("CURB-65 for pneumonia","肺炎严重程度评分 · CURB-65");
      question = captureText(pending.tool)[0];
      add(bi("Case","模拟病例"),
        bi(`A fictional ${age}-year-old with community-acquired pneumonia has no new confusion, a respiratory rate of ${rr}/min and blood pressure of ${sbp}/${dbp} mmHg. Blood urea nitrogen (BUN) is pending. What CURB-65 score can you report now?`,
           `一位 ${age} 岁的社区获得性肺炎患者，无新发意识混乱，呼吸频率 ${rr} 次/分，血压 ${sbp}/${dbp} mmHg。血尿素氮（BUN）结果尚未回报。此时能报告的 CURB-65 评分是多少？`),
        {choices:[{id:"low",title:String(low)},{id:"range",title:range},{id:"high",title:String(high)}],correct:"range",
         hint:bi("Age and respiratory rate each count once. The pending lab could add one more point.","年龄和呼吸频率各计 1 分，尚未回报的化验结果还可能再加 1 分。")});
      add(bi("BUN pending","等待化验"),
        bi(`The score is ${range}. Age and respiratory rate give two points. Urea is missing, so ${low} is the lower bound.`,
           `评分范围为 ${range} 分。年龄和呼吸频率各计 1 分。尿素结果缺失，所以 ${low} 分是下限。`),{...pending,table:curb65Table(pending)});
      add(bi("Lab result","补入 BUN"),
        bi(`BUN is ${bun} mg/dL. Supply bun_mg_dl and keep the other inputs unchanged. What is the corresponding urea level in mmol/L?`,
           `BUN 为 ${bun} mg/dL。用 bun_mg_dl 补入该值，其他参数保持不变。换算成尿素浓度后，数值是多少（mmol/L）？`),
        {tool:complete.tool,args:complete.args,choices:[{id:"converted",title:String(urea)},{id:"same",title:String(bun)},{id:"multiply",title:(bun*2.8).toFixed(1)}],correct:"converted",
         hint:bi("To convert BUN in mg/dL to urea in mmol/L, divide by 2.8.","将以 mg/dL 表示的 BUN 除以 2.8，得到以 mmol/L 表示的尿素浓度。")});
      add(bi("Final score","最终评分"),
        bi(`BUN ${bun} mg/dL converts to ${urea} mmol/L of urea. That exceeds 7 mmol/L and adds one point. Age, respiratory rate and urea give a total of ${score}.`,
           `BUN ${bun} mg/dL 对应尿素 ${urea} mmol/L，超过 7 mmol/L 的阈值，再计 1 分。年龄、呼吸频率和尿素共计 ${score} 分。`),{result:complete.result,table:curb65Table(pending,complete)});
      outcome = bi(`CURB-65 · ${range} points while BUN is pending → ${score} points with BUN ${bun} mg/dL`,
        `CURB-65 · 化验前 ${range} 分 → 补入 BUN ${bun} mg/dL 后为 ${score} 分`);
    } else if (p.skills) {
      const skill = p.skills[0];
      start(tr("task_"+p.id));
      nodes[0].prompt = bi("Use the "+p.id+" skill. ","使用 "+p.id+" 技能。")+question;
      skill.headings.forEach((name,i) => add(bi("Step ","步骤 ")+(i+1),name,{file:skill.steps[i]}));
      outcome = bi("Review the draft against the "+skill.steps.length+" steps in the skill.",
        "按技能定义的 "+skill.steps.length+" 个步骤核对草稿。");
      add(bi("Review","复核"),outcome);
    } else if (data.captures[p.id]) {
      const c = data.captures[p.id], [q,how] = captureText(c.tool);
      start(q);
      add(p.id === "europepmc" ? bi("Internal fallback","内部备用函数") : bi("Call","调用"),how,{args:c.args,tool:c.tool});
      outcome = Object.values(c.result).join(" · ");
      add(bi("Response","返回字段"),bi("Excerpt from the recorded response.","以下为实测返回字段摘录。"),{result:c.result});
      add(check,Object.entries(c.result).map(([k,v])=>k+" = "+v).join(" · "));
    } else {
      source = p.source ? p : byId(selectedSource(p));
      const x = data.index[source.id], {query,id,title,kind,count} = x;
      const hit = {id,title}, doc = {id,title,kind,sections_total:count};
      const get = p.id === "get-reference";
      start(get ? bi("What does "+id+" contain?",id+" 包含哪些内容？") :
        bi("Which record comes first for “"+query+"” in "+source.title+"?","在 "+source.title+" 中检索「"+query+"」，首条命中是什么？"));
      if (!get) add(find,bi("Restrict the query to one collection and return one hit.","限制数据源，只取一条结果。"),
        {tool:"search_medical_references",args:{query,source:source.id,limit:1},result:hit});
      if (p.id !== "search-medical-references") add(read,bi("Read by ID and verify the document title.","按编号读取，核对文档标题。"),
        {tool:"get_reference",args:{id,max_chars:200},result:doc});
      outcome = title+" · "+id;
      add(check,outcome+(p.id === "search-medical-references" ? "" : bi(" · "+count+" sections"," · 共 "+count+" 节")));
    }
    const version = source.source?.version || "v"+source.version;
    const note = p.skills ? bi("Skill walkthrough using the original step files. No model output is simulated.","按技能原始步骤文件演示，未生成模型回答。") :
      bi("Recorded calls with selected response fields. No live requests.","实测调用回放，仅展示部分返回字段，不发起实时请求。");
    const external = ["pubmed-search","pubmed","europepmc","openfda","drug-recall","uptodate"].includes(p.id);
    const origin = external ? bi(" Results may change with the service."," 服务更新后结果可能变化。") : "";
    return {nodes,question,outcome,title,note:source.id+" · "+version+" · "+note+origin,key:p.id+"/"+source.id};
  }

  function renderExample(p) {
    const selected = document.getElementById("selected-source");
    if (selected) selected.innerHTML = linked([selectedSource(p)]);
    const x = walkthrough(p);
    const call = x.nodes.find(node => node.tool);
    const usage = document.getElementById("usage-prompt");
    const prompt = p.skills ? x.nodes[0].prompt : call.tool === "medical_calculator" ? curb65Prompt() : tr("invoke", {
      tool: p.id === "europepmc" ? "pubmed_search" : call.tool,
      args: JSON.stringify(p.id === "europepmc" ? {query:call.args.q, max_results:call.args.max_results} : call.args)
    });
    usage.innerHTML = `<details class="extra"><summary>${bi("Prompt for dsh","可复制的 dsh 提示词")}</summary>${snippet(prompt)}</details>`;
    copyBlocks(usage);
    document.getElementById("example-card").innerHTML = `<div class="panel replay">
      <strong>${esc(x.question)}</strong><div class="mini-path">${x.nodes.slice(0,4).map(n=>`<span>${esc(n.label)}</span>`).join("<i>→</i>")}</div>
      <p class="replay-result">${esc(x.outcome)}</p><p class="note">${esc(x.note)}</p>
      <a class="action" href="#${p.id}.navigator">${bi("Explore the example","进入交互示例")} →</a></div>`;
  }

  const sessions = new Map();
  function navigatorView(x) {
    const nodes = x.nodes;
    const saved = sessions.get(x.key) || {at:0,graph:false,zoom:1,dx:0,dy:0};
    sessions.set(x.key,saved);
    const host = document.getElementById("navigator-body");
    const branches = nodes.filter(n=>n.parent===0).length > 1;
    const width = branches ? 396 : 212;
    const places = nodes.map((node,i) => {
      let depth = 0, root = i;
      for (let k=i;k>0;k=nodes[k].parent) { depth++; root=k; }
      return {x:width/2 + (!branches || !i ? 0 : root===1 ? -96 : 96), y:38+depth*80};
    });
    const height = Math.max(...places.map(n=>n.y))+38;
    function control(action, text, attrs="") {
      return `<button type="button" data-action="${action}" ${attrs}>${esc(text)}</button>`;
    }
    function render() {
      resizer.disconnect();
      const i = saved.at, node = nodes[i], path = new Set();
      for (let k=i;k>=0;k=nodes[k].parent) path.add(k);
      const nav = nodes.map((n,k) => {
        const pos = places[k];
        const style = saved.graph ? `style="left:${pos.x}px;top:${pos.y}px"` : "";
        const branch = branches && !saved.graph && n.parent === 0 ?
          `<span class="branch">${k===1 ? bi("First match","首条命中") : bi("Refine search","筛选候选")}</span>` : "";
        return branch + control(k,n.label,`class="spot ${path.has(k) ? "visited" : ""}" aria-current="${i===k ? "step" : "false"}" ${style}`);
      }).join("");
      const edges = nodes.slice(1).map((n,j) => {
        const a = places[n.parent], b = places[j+1];
        return `<path class="${path.has(j+1) ? "visited" : ""}" d="M${a.x} ${a.y} V${a.y+40} H${b.x} V${b.y-24} m-5 -6 l5 6 5 -6"/>`;
      }).join("");
      const flow = `<div class="map"><div class="canvas" style="width:${width}px;height:${height}px">
        <svg width="${width}" height="${height}" aria-hidden="true">${edges}</svg>${nav}</div></div>
        <div class="map-controls">${control("less","−",'aria-label="'+bi("Zoom out","缩小")+'"')}<output></output>
        ${control("more","+",'aria-label="'+bi("Zoom in","放大")+'"')}${control("fit",bi("Fit","适应画布"))}
        <small>${bi("Drag the background to pan","拖动画布平移")}</small></div>`;
      let next = nodes.map((n,k)=>n.parent === i ? control(k,n.label+" →",'class="next"') : "").join("");
      if (node.choices) next = node.choices.map(c=>control(c.id,c.title)).join("")+'<p class="feedback" role="status"></p>';
      const open = node.table || node.tool === "medical_calculator" ? "" : " open";
      host.innerHTML = `<div class="navigator-controls"><div>${control("steps",bi("Guided","逐步探索"),'aria-pressed="'+!saved.graph+'"')}
        ${control("map",bi("Flowchart","全局流程图"),'aria-pressed="'+saved.graph+'"')}</div>
        <div>${control("back",bi("← Back","← 上一步"),i ? "" : "disabled")}${control("reset",bi("Restart","重新开始"))}</div></div>
        <div class="${saved.graph ? "mapped" : "guided"}">
          <div>${saved.graph ? flow : `<div class="step-list">${nav}</div>`}</div>
          <div class="panel current-step" aria-live="polite">
            <div class="eyebrow">${bi("Step ","步骤 ")}${String(path.size).padStart(2,"0")} · ${esc(node.label)}</div>
            <p><strong>${esc(node.text)}</strong></p>
            ${node.table || ""}
            ${node.prompt ? snippet(node.prompt) : ""}
            ${node.file ? '<div class="skill-step" lang="en"></div>' : ""}
            ${node.tool ? `<code>${esc(node.tool)}</code><details${open}><summary>${bi("Parameters","调用参数")}</summary>${snippet(node.args)}</details>` : ""}
            ${node.result ? `<details${open}><summary>${bi("Response excerpt","返回摘录")}</summary>${snippet(node.result)}</details>` : ""}
            <div class="next-steps">${next || control("reset",bi("Start again","再走一次"))}</div>
          </div></div>`;
      copyBlocks(host);
      if (node.file) {
        const target = host.querySelector(".skill-step");
        load(node.file).then(text => {
          if (!target.isConnected) return;
          target.innerHTML = markdown((text || "").split("\n").slice(1).join("\n"),dirname(node.file),4,"walk-");
          copyBlocks(target);
        });
      }
      if (saved.graph) setupMap();
    }

    function transform() {
      const map = host.querySelector(".map");
      const scale = saved.zoom * Math.min(1,map.clientWidth/width,map.clientHeight/height);
      const board = map.firstElementChild;
      board.style.transform = `translate(${(map.clientWidth-width*scale)/2+saved.dx}px,${(map.clientHeight-height*scale)/2+saved.dy}px) scale(${scale})`;
      host.querySelector("output").textContent = Math.round(saved.zoom*100)+"%";
    }
    const resizer = new ResizeObserver(() => {
      if (host.isConnected && saved.graph) transform();
    });
    function setupMap() {
      const map = host.querySelector(".map");
      resizer.observe(map);
      transform();
      let drag;
      map.onpointerdown = e => {
        if (e.target.closest("button")) return;
        drag = [e.clientX-saved.dx,e.clientY-saved.dy];
        map.setPointerCapture(e.pointerId);
      };
      map.onpointermove = e => {
        if (!drag || !map.hasPointerCapture(e.pointerId)) return;
        saved.dx=e.clientX-drag[0]; saved.dy=e.clientY-drag[1]; transform();
      };
      map.onlostpointercapture = () => {drag=null;};
    }
    host.onclick = e => {
      const button = e.target.closest("[data-action]");
      if (!button) return;
      const a = button.dataset.action;
      if (["less","more","fit"].includes(a)) {
        if (a === "fit") Object.assign(saved,{zoom:1,dx:0,dy:0});
        else saved.zoom = Math.max(0.5,Math.min(3,saved.zoom+(a==="more" ? 0.25 : -0.25)));
        transform(); return;
      }
      const node = nodes[saved.at];
      if (a==="map" || a==="steps") saved.graph = a==="map";
      else if (a==="reset") Object.assign(saved,{at:0,zoom:1,dx:0,dy:0});
      else if (a==="back") saved.at = Math.max(0,node.parent);
      else if (node.choices && node.choices.some(c=>c.id===a)) {
        if (a !== node.correct) {
          host.querySelector(".feedback").textContent = node.hint || bi("The title differs. Compare the next hit.","名称不符，请再核对其他命中。");
          return;
        }
        saved.at++;
      } else saved.at = Number(a);
      render();
      if (a === "map" || a === "steps" || a === "reset" || a === "back") {
        host.querySelector('[aria-pressed="true"]').focus({preventScroll:true});
        host.scrollIntoView({block:"nearest"});
        if (host.getBoundingClientRect().top < 55) host.scrollIntoView({block:"start"});
        return;
      }
      const target = host.querySelector(".current-step");
      target.tabIndex = -1;
      target.focus({preventScroll:true});
      if (target.getBoundingClientRect().top < 0 || target.getBoundingClientRect().top > innerHeight-120)
        target.scrollIntoView({block:"start"});
    };
    render();
  }

  function provenance(p) {
    const s = p.source;
    const link = (url, name) => /^https?:\/\//.test(url) ? `<a href="${esc(url)}">${esc(name)} ↗</a>` : esc(name);
    let html = "";
    if (s) {
      const c = s.counts;
      const scope = c ? bi(num(c.documents)+" documents · "+num(c.sections)+" sections",num(c.documents)+" 份文档 · "+num(c.sections)+" 节") : s.holds;
      html = `<strong>${link(s.url,s.title)}</strong><p>${esc(s.version)}</p><p>${esc(scope || "")}</p>`;
    } else {
      const ids = [...new Set([...p.install.plugins, ...p.install.optional.map(x=>x.id)])].filter(id=>byId(id).source || byId(id).service_image);
      const note = p.service_image ? bi("UpToDate MCP · Edition depends on the connected server.","UpToDate MCP · 内容版本取决于所连接的服务。") :
        p.formulas ? bi("Formula definitions and references are bundled with the plugin.","公式定义和参考出处随插件提供。") :
        p.skills ? bi("The workflow comes from the versioned skill files. Consult the connected sources for data editions.","工作流来自该版本的技能文件。数据版本见其连接的数据源。") :
        bi("The enabled sources determine the edition of each record.","记录版本由启用的数据源决定。");
      html = `<p>${note}</p><div class="reader-list">${linked(ids)}</div>`;
    }
    const pack = s?.pack || p.service_image;
    return stage("provenance","Data provenance","数据来源") + `<div class="panel">${html}
      <small>${link(state.site.repo+"/tree/"+state.site.commit+"/"+p.path,p.id+" v"+p.version)} · ${esc(state.site.commit.slice(0,12))}</small>
      ${pack ? `<details class="method"><summary>SHA-256</summary>${snippet(pack.sha256)}</details>` : ""}</div>`;
  }
  function evidenceFor(p) { return state.site.evidence.filter(x=>x.plugins.includes(p.id)); }
  function scoreBar(result) {
    return `<div class="scoreline"><span class="meter"><i style="width:${100*result.score}%"></i></span>
      <strong>${(result.score*100).toFixed(1)}%</strong></div>`;
  }
  function callRecord(r) {
    return `<details class="method"><summary>${bi("Step ","步骤 ")}${r.step} · <code>${esc(r.tool)}</code></summary>
      <p>${bi("Selected parameters","关键参数")}</p>${snippet(r.params)}
      <p>${bi("Values in the response and final answer","返回与最终回答中均出现的值")}</p>
      ${r.ids.map(v=>`<mark>${esc(v)}</mark>`).join(" ")}</details>`;
  }
  function evidenceNote() {
    return bi("Scores cover the entire task with the same model and input. They do not isolate a single plugin’s effect.",
      "同一模型、同一任务下的整题得分，不能据此推断单个插件的独立贡献。");
  }
  function stories(p) {
    const cases = evidenceFor(p);
    let html = stage("example","Example","交互示例")+'<div id="example-card"></div>';
    if (cases.length) {
      html += stage("evidence","Evidence","效果证据")+`<p class="note">${evidenceNote()}</p>`;
      cases.forEach((r,j)=>{
        html += `<article class="panel case"><div class="eyebrow">R3 · ${esc(r.model)} · ${esc(r.task)}</div>
          <strong>${esc(bi(...r.title))}</strong><p>${esc(bi(...r.focus))}</p>
          <div class="pair"><div>${bi("No plugins","无插件")}${scoreBar(r.baseline)}</div><div>R3${scoreBar(r.final)}</div></div>
          ${callRecord(r)}
          <a class="action" href="#${p.id}.compare-${j+1}">${bi("Compare runs","对照评测轨迹")} →</a></article>`;
      });
    }
    return html + provenance(p);
  }

  function comparison(r) {
    const b=r.baseline, f=r.final;
    function row(name,left,right,same=false) {
      return `<div class="phase ${same ? "common" : ""}"><div class="phase-title">${name}</div>
        <div class="pair"><div>${left}</div><div>${right}</div></div></div>`;
    }
    function run(x,ckpt) {
      return `<code>${esc(x.run)}</code><small>${ckpt}<br>${esc(x.record)}</small>`;
    }
    function excerpt(x,values) {
      return `<small>${bi("Step ","步骤 ")}${x.write} · reply.md</small>` +
        values.map(text=>`<blockquote lang="en">${esc(text)}</blockquote>`).join("");
    }
    const task = `<strong>${esc(bi(...r.title))}</strong><small>${esc(r.task)} · ${esc(r.hash)}</small>`;
    const absent = bi("No matching plugin call","无对应插件调用");
    const adopted = r.ids.map(v=>`<mark>${esc(v)}</mark>`).join(" ");
    const also = r.also.length ? bi("Also present in baseline: ","基线中也出现了 ")+esc(r.also.join(", ")) : bi("None of the highlighted values appear verbatim.","未出现高亮值的原文。");
    return `<p>${esc(bi(...r.focus))}</p><div class="eyebrow">HealthBench Professional · ${esc(r.model)}</div>
      <div class="comparison panel">
        <label><input id="diff-only" type="checkbox"> ${bi("Differences only","只看差异")}</label>
        <div class="pair pair-head"><div>${bi("No plugins","无插件基线")}</div><div>${bi("R3 final","R3 最终版")}</div></div>
        ${row(bi("Runs","运行记录"),run(b,"207b0f036191"),run(f,"859fe6ef1980"))}
        ${row(bi("Same task","同题输入"),task,task,true)}
        ${row(bi("Plugin call","插件调用"),absent,callRecord(r))}
        ${row(bi("Final answer excerpts","最终回答摘录"),excerpt(b,[r.before]),excerpt(f,r.after))}
        ${row(bi("Adopted values","采用情况"),also,adopted)}
        ${row(bi("Task score","任务得分"),scoreBar(b),scoreBar(f))}
      </div><p class="note">${evidenceNote()} ${bi("Selected, redacted excerpts are aligned by stage. Step numbers belong to each original run.",
      "仅展示脱敏摘录，按任务阶段对齐。步骤编号来自各自原始轨迹。")}</p>`;
  }
  function showDetail(p, detail) {
    const walk = detail === "navigator", back = walk ? "example" : "evidence";
    const r = walk ? null : evidenceFor(p)[Number(detail.slice(-1))-1];
    const label = walk ? bi("Example","交互示例") : bi("Evidence","效果证据");
    const x = walk ? walkthrough(p) : null;
    const title = walk ? x.title || bi("Explore ","探索 ")+p.id : bi(...r.title);
    main.innerHTML = `<nav class="crumbs"><a href="#${p.id}.${back}">← ${p.id} / ${label}</a></nav>
      <div class="detail"><h1>${esc(title)}</h1>${walk ?
        `<p class="note">${esc(x.note)}</p><div id="navigator-body"></div>` : comparison(r)}</div>`;
    if (walk) navigatorView(x);
    else {
      const box = document.getElementById("diff-only");
      box.onchange = () => { main.querySelector(".common").hidden = box.checked; };
      copyBlocks(main);
    }
    pages();
    contents();
  }
