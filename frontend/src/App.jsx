import React, { useCallback, useEffect, useMemo, useState } from "react";

const STAGES = [
  { id: "迁程眉", hint: "开程与客机入档" },
  { id: "争机证", hint: "双活同机留证·世代同屏" },
  { id: "客机档", hint: "源侧客机名册·可迁徽只读" },
  { id: "预拷流水", hint: "首轮页流入轨" },
  { id: "脏页环", hint: "迭代追赶到收敛" },
  { id: "切轨窗", hint: "短窗停机切轨" },
  { id: "认领席", hint: "对端起卷认领" },
  { id: "页差帘", hint: "源对端页账" },
  { id: "迁成核", hint: "四位同票+争机证核对" },
];

async function api(path, opts) {
  const r = await fetch(`/api${path}`, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  return r.json();
}

function say(path, r) {
  if (!r) return { text: "无应答", bad: true };
  if (r.ok === false && r.err) return { text: r.err, bad: true };
  if (path === "/迁面卸净") return { text: `迁面已卸净 · 世代 ${r.迁面世代 ?? "—"}` };
  if (path === "/纳入客机") return { text: r.msg || `已纳入客机 ${r.纳入 ?? ""}`.trim() };
  if (path === "/开迁程") return { text: `迁程 ${r.程号} 已开 · 预拷 ${r.流水号}` };
  if (path === "/争机/开迁闸") {
    return r.race === "race_ok"
      ? { text: `坐稳一椅 · ${r.入口令牌} · 程 ${r.程号} · 世代 ${r.争机世代} · ${r.锁序}`, bad: false }
      : { text: `${r.err} · ${r.race} · 证 ${r.争机证 ?? "—"}`, bad: true };
  }
  if (path === "/争机/揭证") {
    return { text: `证 ${r.证号} 已揭 · ${r.因} · 世代 ${r.争机世代}` };
  }
  if (path === "/争机/清残") {
    return { text: `半写已清 · 占席 ${r.清占席} · 认领 ${r.清认领}` };
  }
  if (path === "/追赶一轮") {
    return {
      text: `第 ${r.迭代} 轮 · 脏页 ${r.脏页数} · ${r.收敛 === "是" ? "已收敛" : "未收敛"}`,
    };
  }
  if (path === "/开窗切轨") return { text: `切轨窗 ${r.窗号} 已合 · 停机 ${r.停机毫秒} ms` };
  if (path === "/对端认领起卷") {
    const pass = r.迁成核?.通过;
    return {
      text: `认领 ${r.席号} · 卷 ${r.对端卷号} · ${pass ? "迁成核通过" : "迁成核未齐"}`,
      bad: !pass,
    };
  }
  if (path === "/零一主链") {
    const pass = r.迁成核?.通过;
    return {
      text: pass ? `主链跑通 · 程 ${r.迁成核?.程号 || r.开迁?.程号 || ""}` : (r.err || "主链未齐"),
      bad: !pass,
    };
  }
  return { text: "已完成", bad: false };
}

function Sheet({ rows, cols }) {
  if (!rows?.length) return <p className="empty">这一站还没有行</p>;
  return (
    <div className="sheet">
      <table>
        <thead>
          <tr>{cols.map((c) => <th key={c}>{c}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>{cols.map((c) => <td key={c}>{String(row[c] ?? "")}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function 小节标题({ children }) {
  return <h3 className="subhead">{children}</h3>;
}

export default function App() {
  const [stage, setStage] = useState("迁程眉");
  const [data, setData] = useState(null);
  const [flash, setFlash] = useState({ text: "", bad: false });

  const load = useCallback(async () => {
    const d = await api("/总览");
    setData(d);
  }, []);

  useEffect(() => { load(); }, [load]);

  const act = async (path, body) => {
    const r = await api(path, {
      method: "POST",
      body: body ? JSON.stringify(body) : undefined,
    });
    setFlash(say(path, r));
    await load();
  };

  const 核 = data?.迁成核;
  const 争机分核 = 核?.争机证;

  const panel = useMemo(() => {
    if (!data) return <p className="empty">加载中…</p>;
    if (stage === "迁程眉") {
      return (
        <>
          <div className="ops">
            <button className="primary" onClick={() => act("/迁面卸净")}>迁面卸净</button>
            <button onClick={() => act("/纳入客机")}>纳入客机</button>
            <button onClick={() => act("/开迁程", { 机号: "机甲", 源宿: "宿甲", 对端宿: "宿乙" })}>开迁程</button>
            <button onClick={() => act("/零一主链")}>一键主链</button>
          </div>
          <小节标题>入口令牌（同机甲乙两枚，分匣保管）</小节标题>
          <Sheet rows={data.入口令牌} cols={["令牌", "机号", "保管位", "态"]} />
          <小节标题>可迁徽（后端裁决，前端只读，不许加减）</小节标题>
          <div className="badge-row">
            {data.客机.map((g) => (
              <span className={`badge ${g.可迁徽 === "亮" ? "on" : "off"}`} key={g.机号}>
                {g.机号} · 可迁徽{g.可迁徽}
              </span>
            ))}
          </div>
          <小节标题>认领席 · 争机占席（一把椅子只准一块名牌）</小节标题>
          <Sheet rows={data.争机占席} cols={["机号", "程号", "令牌", "争机世代", "态"]} />
          <div className="ops">
            <button
              className="primary"
              onClick={() => act("/争机/开迁闸", { 机号: "机甲", 入口令牌: "令-机甲-甲", 锁序: "客先" })}
            >
              甲令牌开迁（客先）
            </button>
            <button
              onClick={() => act("/争机/开迁闸", { 机号: "机甲", 入口令牌: "令-机甲-乙", 锁序: "席先" })}
            >
              乙令牌开迁（席先）
            </button>
            <button onClick={() => act("/争机/揭证", { 机号: "机甲", 入口令牌: "令-机甲-甲" })}>揭争机证</button>
            <button onClick={() => act("/争机/清残", { 机号: "机甲" })}>清半写残</button>
          </div>
          <小节标题>迁程条（未完成也未作废时，活程只准一份）</小节标题>
          <Sheet rows={data.迁程} cols={["程号", "机号", "源宿", "对端宿", "世代", "态", "入口令牌", "争机世代"]} />
        </>
      );
    }
    if (stage === "争机证") {
      return (
        <>
          <小节标题>争机证 · 双活同机必留证（机号与争机世代同屏，甲乙令牌同列）</小节标题>
          <Sheet
            rows={data.争机证}
            cols={["证号", "机号", "争机世代", "甲令牌", "乙令牌", "胜者令牌", "败者令牌", "因", "态", "刻"]}
          />
        </>
      );
    }
    if (stage === "客机档") {
      // 可迁徽只由后端裁决，前端只读展示，不许加减
      return <Sheet rows={data.客机} cols={["机号", "名文", "内存页估", "态", "可迁徽"]} />;
    }
    if (stage === "预拷流水") {
      return <Sheet rows={data.预拷} cols={["流水号", "程号", "轮次", "页数", "字节估"]} />;
    }
    if (stage === "脏页环") {
      return (
        <>
          <div className="ops">
            <button className="primary" onClick={() => act("/追赶一轮", {})}>追赶一轮</button>
          </div>
          <Sheet rows={data.脏页} cols={["环号", "程号", "迭代", "脏页数", "收敛"]} />
        </>
      );
    }
    if (stage === "切轨窗") {
      return (
        <>
          <div className="ops">
            <button className="primary" onClick={() => act("/开窗切轨", {})}>开窗切轨</button>
          </div>
          <Sheet rows={data.切轨} cols={["窗号", "程号", "停机毫秒", "态"]} />
        </>
      );
    }
    if (stage === "认领席") {
      return (
        <>
          <div className="ops">
            <button className="primary" onClick={() => act("/对端认领起卷", {})}>对端认领起卷</button>
          </div>
          <Sheet rows={data.认领} cols={["席号", "机号", "程号", "对端卷号", "态"]} />
        </>
      );
    }
    if (stage === "页差帘") {
      return <Sheet rows={data.页差} cols={["帘号", "程号", "源页账", "对端页账", "差数"]} />;
    }
    if (stage === "迁成核") {
      return (
        <>
          <p className={`verdict ${核?.通过 ? "pass" : "fail"}`}>
            {核?.通过 ? "核对通过" : `未通过 · ${核?.原因 || "迁程未齐"}`}
          </p>
          <div className="meter">
            {[
              ["预拷已入", 核?.预拷已入],
              ["追赶收敛", 核?.追赶收敛],
              ["切轨已合", 核?.切轨已合],
              ["对端已起", 核?.对端已起],
            ].map(([k, v]) => (
              <div className="cell" key={k}>
                <strong>{k}</strong>
                <span className={v ? "pass" : "fail"}>{v ? "是" : "否"}</span>
              </div>
            ))}
          </div>
          <小节标题>争机证分核（双活同机必须能指认）</小节标题>
          <div className="meter">
            <div className="cell">
              <strong>双活同机</strong>
              <span className={争机分核?.通过 ? "pass" : "fail"}>
                {(争机分核?.双活同机?.length && 争机分核.双活同机.join("、")) || "无"}
              </span>
            </div>
            <div className="cell">
              <strong>半写占位</strong>
              <span className={争机分核?.半写占位?.length ? "fail" : "pass"}>
                {(争机分核?.半写占位?.length && 争机分核.半写占位.join("、")) || "无"}
              </span>
            </div>
            <div className="cell">
              <strong>未揭证</strong>
              <span className={争机分核?.未揭证?.length ? "fail" : "pass"}>
                {(争机分核?.未揭证?.length && 争机分核.未揭证.join("、")) || "无"}
              </span>
            </div>
            <div className="cell">
              <strong>争机裁决</strong>
              <span className={争机分核?.通过 ? "pass" : "fail"}>{争机分核?.通过 ? "通过" : 争机分核?.因 || "未通过"}</span>
            </div>
          </div>
        </>
      );
    }
    return null;
  }, [stage, data, 核, 争机分核]);

  return (
    <div className="app">
      <aside className="hero">
        <h1 className="brand">活迁</h1>
        <p className="lead">预拷入轨，脏页追赶，短窗切轨，对端起卷。双程争机一椅一名牌，争机证与页账同票可核。</p>
        <nav className="spine" aria-label="迁程站点">
          {STAGES.map((s) => (
            <button
              key={s.id}
              type="button"
              className={s.id === stage ? "active" : ""}
              onClick={() => setStage(s.id)}
            >
              {s.id}
              <span className="hint">{s.hint}</span>
            </button>
          ))}
        </nav>
      </aside>
      <main className="work">
        <div className="work-head">
          <h2>{stage}</h2>
        </div>
        {flash.text ? (
          <p className={`flash${flash.bad ? " bad" : ""}`}>{flash.text}</p>
        ) : (
          <p className="flash" />
        )}
        {panel}
      </main>
    </div>
  );
}
