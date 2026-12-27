import { Plus, Trash2 } from "lucide-react";

interface TemplateParamsEditorProps {
  templateId: string;
  config: Record<string, unknown>;
  onChange: (next: Record<string, unknown>) => void;
}

type ObjRecord = Record<string, unknown>;

function asString(val: unknown, fallback = ""): string {
  return typeof val === "string" ? val : fallback;
}

function asNumber(val: unknown, fallback = 1): number {
  const n = Number(val);
  return Number.isFinite(n) ? n : fallback;
}

function asArray(val: unknown): ObjRecord[] {
  return Array.isArray(val) ? (val as ObjRecord[]) : [];
}

export function TemplateParamsEditor({
  templateId,
  config,
  onChange,
}: TemplateParamsEditorProps) {
  function setField(key: string, value: unknown) {
    onChange({ ...config, [key]: value });
  }

  if (templateId === "title_animation") {
    return (
      <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
        <div className="field">
          <label className="field-label">On-Screen Title (English)</label>
          <input
            className="input"
            value={asString(config.title)}
            onChange={(e) => setField("title", e.target.value)}
            placeholder="Main lesson title"
          />
        </div>
        <div className="field">
          <label className="field-label">Subtitle (English)</label>
          <input
            className="input"
            value={asString(config.subtitle)}
            onChange={(e) => setField("subtitle", e.target.value)}
            placeholder="Short supporting line"
          />
        </div>
        <div className="field">
          <label className="field-label">Section Label / Eyebrow</label>
          <input
            className="input"
            value={asString(config.eyebrow)}
            onChange={(e) => setField("eyebrow", e.target.value)}
            placeholder="e.g. CHAPTER 1"
          />
        </div>
      </div>
    );
  }

  if (templateId === "flow_diagram") {
    const nodes = asArray(config.nodes);
    return (
      <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
        <div className="form-grid">
          <div className="field">
            <label className="field-label">Diagram Title</label>
            <input
              className="input"
              value={asString(config.title)}
              onChange={(e) => setField("title", e.target.value)}
            />
          </div>
          <div className="field">
            <label className="field-label">Direction</label>
            <select
              className="select"
              value={asString(config.direction, "horizontal")}
              onChange={(e) => setField("direction", e.target.value)}
            >
              <option value="horizontal">Horizontal</option>
              <option value="vertical">Vertical</option>
            </select>
          </div>
        </div>

        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <span className="field-label">Nodes ({nodes.length})</span>
          <button
            type="button"
            className="btn btn-sm"
            onClick={() =>
              setField("nodes", [
                ...nodes,
                {
                  id: `step_${nodes.length + 1}`,
                  label: `Step ${nodes.length + 1}`,
                  description: "",
                },
              ])
            }
          >
            <Plus size={13} /> Add Node
          </button>
        </div>

        {nodes.map((node, idx) => (
          <div
            key={idx}
            style={{
              background: "var(--bg-input)",
              border: "1px solid var(--border-subtle)",
              borderRadius: "var(--radius-md)",
              padding: 10,
              display: "flex",
              flexDirection: "column",
              gap: 8,
            }}
          >
            <div style={{ display: "flex", gap: 8 }}>
              <input
                className="input mono"
                style={{ width: 120 }}
                value={asString(node.id)}
                onChange={(e) => {
                  const next = [...nodes];
                  next[idx] = { ...node, id: e.target.value };
                  setField("nodes", next);
                }}
                placeholder="id"
              />
              <input
                className="input"
                style={{ flex: 1 }}
                value={asString(node.label)}
                onChange={(e) => {
                  const next = [...nodes];
                  next[idx] = { ...node, label: e.target.value };
                  setField("nodes", next);
                }}
                placeholder="Node label"
              />
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                onClick={() => setField("nodes", nodes.filter((_, i) => i !== idx))}
                disabled={nodes.length <= 2}
                style={{ color: "var(--status-err)" }}
                title="Remove node (min 2)"
              >
                <Trash2 size={13} />
              </button>
            </div>
            <input
              className="input"
              value={asString(node.description)}
              onChange={(e) => {
                const next = [...nodes];
                next[idx] = { ...node, description: e.target.value };
                setField("nodes", next);
              }}
              placeholder="Short description (optional)"
            />
          </div>
        ))}
      </div>
    );
  }

  if (templateId === "architecture_diagram") {
    const components = asArray(config.components);
    const connections = asArray(config.connections);
    return (
      <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
        <div className="field">
          <label className="field-label">Diagram Title</label>
          <input
            className="input"
            value={asString(config.title)}
            onChange={(e) => setField("title", e.target.value)}
          />
        </div>

        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <span className="field-label">Components ({components.length})</span>
          <button
            type="button"
            className="btn btn-sm"
            onClick={() =>
              setField("components", [
                ...components,
                {
                  id: `comp_${components.length + 1}`,
                  label: `Service ${components.length + 1}`,
                  layer: "service",
                  description: "",
                },
              ])
            }
          >
            <Plus size={13} /> Add Component
          </button>
        </div>

        {components.map((comp, idx) => (
          <div
            key={idx}
            style={{
              background: "var(--bg-input)",
              border: "1px solid var(--border-subtle)",
              borderRadius: "var(--radius-md)",
              padding: 8,
              display: "flex",
              gap: 6,
            }}
          >
            <input
              className="input mono"
              style={{ width: 96 }}
              value={asString(comp.id)}
              onChange={(e) => {
                const next = [...components];
                next[idx] = { ...comp, id: e.target.value };
                setField("components", next);
              }}
              placeholder="id"
            />
            <input
              className="input"
              style={{ flex: 1 }}
              value={asString(comp.label)}
              onChange={(e) => {
                const next = [...components];
                next[idx] = { ...comp, label: e.target.value };
                setField("components", next);
              }}
              placeholder="Label"
            />
            <input
              className="input"
              style={{ width: 88 }}
              value={asString(comp.layer, "service")}
              onChange={(e) => {
                const next = [...components];
                next[idx] = { ...comp, layer: e.target.value };
                setField("components", next);
              }}
              placeholder="layer"
            />
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={() =>
                setField("components", components.filter((_, i) => i !== idx))
              }
              disabled={components.length <= 2}
              style={{ color: "var(--status-err)" }}
            >
              <Trash2 size={13} />
            </button>
          </div>
        ))}

        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginTop: 4 }}>
          <span className="field-label">Connections ({connections.length})</span>
          <button
            type="button"
            className="btn btn-sm"
            onClick={() =>
              setField("connections", [
                ...connections,
                {
                  from_id: asString(components[0]?.id, ""),
                  to_id: asString(components[1]?.id ?? components[0]?.id, ""),
                  label: "",
                },
              ])
            }
          >
            <Plus size={13} /> Add Link
          </button>
        </div>

        {connections.map((conn, idx) => (
          <div key={idx} style={{ display: "flex", gap: 6, alignItems: "center" }}>
            <select
              className="select mono"
              value={asString(conn.from_id)}
              onChange={(e) => {
                const next = [...connections];
                next[idx] = { ...conn, from_id: e.target.value };
                setField("connections", next);
              }}
            >
              {components.map((c) => (
                <option key={asString(c.id)} value={asString(c.id)}>
                  {asString(c.id)}
                </option>
              ))}
            </select>
            <span style={{ color: "var(--text-muted)" }}>→</span>
            <select
              className="select mono"
              value={asString(conn.to_id)}
              onChange={(e) => {
                const next = [...connections];
                next[idx] = { ...conn, to_id: e.target.value };
                setField("connections", next);
              }}
            >
              {components.map((c) => (
                <option key={asString(c.id)} value={asString(c.id)}>
                  {asString(c.id)}
                </option>
              ))}
            </select>
            <input
              className="input"
              value={asString(conn.label)}
              onChange={(e) => {
                const next = [...connections];
                next[idx] = { ...conn, label: e.target.value };
                setField("connections", next);
              }}
              placeholder="label"
            />
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={() =>
                setField("connections", connections.filter((_, i) => i !== idx))
              }
              style={{ color: "var(--status-err)" }}
            >
              <Trash2 size={13} />
            </button>
          </div>
        ))}
      </div>
    );
  }

  if (templateId === "code_walkthrough") {
    const highlights = asArray(config.highlights);
    return (
      <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
        <div className="form-grid">
          <div className="field">
            <label className="field-label">Title</label>
            <input
              className="input"
              value={asString(config.title)}
              onChange={(e) => setField("title", e.target.value)}
            />
          </div>
          <div className="field">
            <label className="field-label">Code Language</label>
            <input
              className="input mono"
              value={asString(config.language, "python")}
              onChange={(e) => setField("language", e.target.value)}
            />
          </div>
        </div>
        <div className="field">
          <label className="field-label">Code Snippet</label>
          <textarea
            className="textarea mono"
            style={{ minHeight: 130, fontSize: 12 }}
            value={asString(config.code)}
            onChange={(e) => setField("code", e.target.value)}
          />
        </div>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <span className="field-label">Line Highlights ({highlights.length})</span>
          <button
            type="button"
            className="btn btn-sm"
            onClick={() =>
              setField("highlights", [
                ...highlights,
                { line_start: 1, line_end: 1, label: "" },
              ])
            }
          >
            <Plus size={13} /> Add Highlight
          </button>
        </div>
        {highlights.map((hl, idx) => (
          <div key={idx} style={{ display: "flex", gap: 6, alignItems: "center" }}>
            <input
              type="number"
              min={1}
              className="input mono"
              style={{ width: 64 }}
              value={asNumber(hl.line_start, 1)}
              onChange={(e) => {
                const next = [...highlights];
                next[idx] = { ...hl, line_start: Number(e.target.value) || 1 };
                setField("highlights", next);
              }}
              title="Start line"
            />
            <span style={{ color: "var(--text-muted)" }}>–</span>
            <input
              type="number"
              min={1}
              className="input mono"
              style={{ width: 64 }}
              value={asNumber(hl.line_end, 1)}
              onChange={(e) => {
                const next = [...highlights];
                next[idx] = { ...hl, line_end: Number(e.target.value) || 1 };
                setField("highlights", next);
              }}
              title="End line"
            />
            <input
              className="input"
              style={{ flex: 1 }}
              value={asString(hl.label)}
              onChange={(e) => {
                const next = [...highlights];
                next[idx] = { ...hl, label: e.target.value };
                setField("highlights", next);
              }}
              placeholder="Annotation label"
            />
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={() =>
                setField("highlights", highlights.filter((_, i) => i !== idx))
              }
              style={{ color: "var(--status-err)" }}
            >
              <Trash2 size={13} />
            </button>
          </div>
        ))}
      </div>
    );
  }

  if (templateId === "step_by_step") {
    const steps = asArray(config.steps);
    return (
      <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
        <div className="field">
          <label className="field-label">Heading (English)</label>
          <input
            className="input"
            value={asString(config.title)}
            onChange={(e) => setField("title", e.target.value)}
          />
        </div>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <span className="field-label">Steps ({steps.length})</span>
          <button
            type="button"
            className="btn btn-sm"
            onClick={() =>
              setField("steps", [
                ...steps,
                { title: `Step ${steps.length + 1}`, detail: "" },
              ])
            }
          >
            <Plus size={13} /> Add Step
          </button>
        </div>
        {steps.map((step, idx) => (
          <div
            key={idx}
            style={{
              background: "var(--bg-input)",
              border: "1px solid var(--border-subtle)",
              borderRadius: "var(--radius-md)",
              padding: 8,
              display: "flex",
              flexDirection: "column",
              gap: 6,
            }}
          >
            <div style={{ display: "flex", gap: 6 }}>
              <input
                className="input"
                style={{ flex: 1 }}
                value={asString(step.title)}
                onChange={(e) => {
                  const next = [...steps];
                  next[idx] = { ...step, title: e.target.value };
                  setField("steps", next);
                }}
                placeholder="Step title"
              />
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                onClick={() => setField("steps", steps.filter((_, i) => i !== idx))}
                disabled={steps.length <= 1}
                style={{ color: "var(--status-err)" }}
              >
                <Trash2 size={13} />
              </button>
            </div>
            <input
              className="input"
              value={asString(step.detail)}
              onChange={(e) => {
                const next = [...steps];
                next[idx] = { ...step, detail: e.target.value };
                setField("steps", next);
              }}
              placeholder="Detail (optional)"
            />
          </div>
        ))}
      </div>
    );
  }

  if (templateId === "math_graph") {
    const curves = asArray(config.curves);
    return (
      <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
        <div className="field">
          <label className="field-label">Graph Title</label>
          <input className="input" value={asString(config.title)} onChange={(e) => setField("title", e.target.value)} />
        </div>
        <div className="form-grid" style={{ gridTemplateColumns: "repeat(4, minmax(0, 1fr))" }}>
          <div className="field"><label className="field-label">x min</label><input type="number" className="input mono" value={asNumber(config.x_min, 0)} onChange={(e) => setField("x_min", Number(e.target.value))} /></div>
          <div className="field"><label className="field-label">x max</label><input type="number" className="input mono" value={asNumber(config.x_max, 6)} onChange={(e) => setField("x_max", Number(e.target.value))} /></div>
          <div className="field"><label className="field-label">y min</label><input type="number" className="input mono" value={asNumber(config.y_min, 0)} onChange={(e) => setField("y_min", Number(e.target.value))} /></div>
          <div className="field"><label className="field-label">y max</label><input type="number" className="input mono" value={asNumber(config.y_max, 12)} onChange={(e) => setField("y_max", Number(e.target.value))} /></div>
        </div>
        <div className="form-grid">
          <div className="field"><label className="field-label">X Label</label><input className="input mono" value={asString(config.x_label, "x")} onChange={(e) => setField("x_label", e.target.value)} /></div>
          <div className="field"><label className="field-label">Y Label</label><input className="input mono" value={asString(config.y_label, "f(x)")} onChange={(e) => setField("y_label", e.target.value)} /></div>
        </div>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <span className="field-label">Curves ({curves.length})</span>
          <button type="button" className="btn btn-sm" onClick={() => setField("curves", [...curves, { label: `f${curves.length + 1}`, expression: "x", color_slot: "primary" }])}>
            <Plus size={13} /> Add Curve
          </button>
        </div>
        {curves.map((c, idx) => (
          <div key={idx} style={{ display: "flex", gap: 6, alignItems: "center" }}>
            <input className="input" style={{ width: 120 }} value={asString(c.label)} onChange={(e) => { const n = [...curves]; n[idx] = { ...c, label: e.target.value }; setField("curves", n); }} placeholder="Label" />
            <input className="input mono" style={{ flex: 1 }} value={asString(c.expression)} onChange={(e) => { const n = [...curves]; n[idx] = { ...c, expression: e.target.value }; setField("curves", n); }} placeholder="e.g. log(x+1), 0.5*x**2" />
            <select className="select" style={{ width: 105 }} value={asString(c.color_slot, "primary")} onChange={(e) => { const n = [...curves]; n[idx] = { ...c, color_slot: e.target.value }; setField("curves", n); }}>
              <option value="primary">primary</option>
              <option value="secondary">secondary</option>
              <option value="highlight">highlight</option>
            </select>
            <button type="button" className="btn btn-ghost btn-sm" disabled={curves.length <= 1} onClick={() => setField("curves", curves.filter((_, i) => i !== idx))} style={{ color: "var(--status-err)" }}><Trash2 size={13} /></button>
          </div>
        ))}
      </div>
    );
  }

  if (templateId === "geometric_animation") {
    const shapes = asArray(config.shapes);
    return (
      <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
        <div className="field"><label className="field-label">Title</label><input className="input" value={asString(config.title)} onChange={(e) => setField("title", e.target.value)} /></div>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <span className="field-label">Shapes ({shapes.length})</span>
          <button type="button" className="btn btn-sm" onClick={() => setField("shapes", [...shapes, { shape: "circle", label: "", x: 0, y: 0, size: 1.0, color_slot: "primary" }])}><Plus size={13} /> Add Shape</button>
        </div>
        {shapes.map((sh, idx) => (
          <div key={idx} style={{ background: "var(--bg-input)", border: "1px solid var(--border-subtle)", borderRadius: "var(--radius-md)", padding: 8, display: "flex", flexWrap: "wrap", gap: 6, alignItems: "center" }}>
            <select className="select" style={{ width: 112 }} value={asString(sh.shape, "circle")} onChange={(e) => { const n = [...shapes]; n[idx] = { ...sh, shape: e.target.value }; setField("shapes", n); }}>
              <option value="circle">circle</option><option value="square">square</option><option value="rectangle">rectangle</option><option value="triangle">triangle</option><option value="dot">dot</option>
            </select>
            <input className="input" style={{ flex: 1, minWidth: 100 }} value={asString(sh.label)} onChange={(e) => { const n = [...shapes]; n[idx] = { ...sh, label: e.target.value }; setField("shapes", n); }} placeholder="Label" />
            <input type="number" step="0.2" className="input mono" style={{ width: 64 }} value={asNumber(sh.x, 0)} onChange={(e) => { const n = [...shapes]; n[idx] = { ...sh, x: Number(e.target.value) }; setField("shapes", n); }} title="X" />
            <input type="number" step="0.2" className="input mono" style={{ width: 64 }} value={asNumber(sh.y, 0)} onChange={(e) => { const n = [...shapes]; n[idx] = { ...sh, y: Number(e.target.value) }; setField("shapes", n); }} title="Y" />
            <input type="number" step="0.1" min="0.2" max="3.5" className="input mono" style={{ width: 64 }} value={asNumber(sh.size, 1.0)} onChange={(e) => { const n = [...shapes]; n[idx] = { ...sh, size: Number(e.target.value) }; setField("shapes", n); }} title="Size" />
            <select className="select" style={{ width: 100 }} value={asString(sh.color_slot, "primary")} onChange={(e) => { const n = [...shapes]; n[idx] = { ...sh, color_slot: e.target.value }; setField("shapes", n); }}>
              <option value="primary">primary</option><option value="secondary">secondary</option><option value="highlight">highlight</option>
            </select>
            <button type="button" className="btn btn-ghost btn-sm" disabled={shapes.length <= 1} onClick={() => setField("shapes", shapes.filter((_, i) => i !== idx))} style={{ color: "var(--status-err)" }}><Trash2 size={13} /></button>
          </div>
        ))}
        <div className="field"><label className="field-label">Bottom Annotation</label><input className="input" value={asString(config.annotation)} onChange={(e) => setField("annotation", e.target.value)} /></div>
      </div>
    );
  }

  if (templateId === "terminal_simulation") {
    const commands = asArray(config.commands);
    return (
      <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
        <div className="form-grid">
          <div className="field"><label className="field-label">Window Title</label><input className="input" value={asString(config.title)} onChange={(e) => setField("title", e.target.value)} /></div>
          <div className="field"><label className="field-label">Prompt</label><input className="input mono" value={asString(config.prompt, "$")} onChange={(e) => setField("prompt", e.target.value)} /></div>
        </div>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <span className="field-label">Commands ({commands.length})</span>
          <button type="button" className="btn btn-sm" onClick={() => setField("commands", [...commands, { command: "", output: "" }])}><Plus size={13} /> Add Command</button>
        </div>
        {commands.map((cmd, idx) => (
          <div key={idx} style={{ background: "var(--bg-input)", border: "1px solid var(--border-subtle)", borderRadius: "var(--radius-md)", padding: 8, display: "flex", flexDirection: "column", gap: 6 }}>
            <div style={{ display: "flex", gap: 6 }}>
              <input className="input mono" style={{ flex: 1 }} value={asString(cmd.command)} onChange={(e) => { const n = [...commands]; n[idx] = { ...cmd, command: e.target.value }; setField("commands", n); }} placeholder="shell command" />
              <button type="button" className="btn btn-ghost btn-sm" disabled={commands.length <= 1} onClick={() => setField("commands", commands.filter((_, i) => i !== idx))} style={{ color: "var(--status-err)" }}><Trash2 size={13} /></button>
            </div>
            <textarea className="textarea mono" style={{ minHeight: 54, fontSize: 11.5 }} value={asString(cmd.output)} onChange={(e) => { const n = [...commands]; n[idx] = { ...cmd, output: e.target.value }; setField("commands", n); }} placeholder="stdout lines..." />
          </div>
        ))}
      </div>
    );
  }

  if (templateId === "packet_animation") {
    const endpoints = asArray(config.endpoints);
    const packets = asArray(config.packets);
    return (
      <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
        <div className="field"><label className="field-label">Title</label><input className="input" value={asString(config.title)} onChange={(e) => setField("title", e.target.value)} /></div>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <span className="field-label">Endpoints ({endpoints.length})</span>
          <button type="button" className="btn btn-sm" onClick={() => setField("endpoints", [...endpoints, { id: `ep_${endpoints.length + 1}`, label: `Node ${endpoints.length + 1}`, role: "node" }])}><Plus size={13} /> Add Endpoint</button>
        </div>
        {endpoints.map((ep, idx) => (
          <div key={idx} style={{ display: "flex", gap: 6 }}>
            <input className="input mono" style={{ width: 96 }} value={asString(ep.id)} onChange={(e) => { const n = [...endpoints]; n[idx] = { ...ep, id: e.target.value }; setField("endpoints", n); }} placeholder="id" />
            <input className="input" style={{ flex: 1 }} value={asString(ep.label)} onChange={(e) => { const n = [...endpoints]; n[idx] = { ...ep, label: e.target.value }; setField("endpoints", n); }} placeholder="Label" />
            <input className="input" style={{ width: 96 }} value={asString(ep.role)} onChange={(e) => { const n = [...endpoints]; n[idx] = { ...ep, role: e.target.value }; setField("endpoints", n); }} placeholder="Role" />
            <button type="button" className="btn btn-ghost btn-sm" disabled={endpoints.length <= 2} onClick={() => setField("endpoints", endpoints.filter((_, i) => i !== idx))} style={{ color: "var(--status-err)" }}><Trash2 size={13} /></button>
          </div>
        ))}
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginTop: 4 }}>
          <span className="field-label">Packets ({packets.length})</span>
          <button type="button" className="btn btn-sm" onClick={() => setField("packets", [...packets, { from_id: asString(endpoints[0]?.id), to_id: asString(endpoints[1]?.id ?? endpoints[0]?.id), label: "MSG", payload: "", color_slot: "primary" }])}><Plus size={13} /> Add Packet</button>
        </div>
        {packets.map((pkt, idx) => (
          <div key={idx} style={{ display: "flex", gap: 6, flexWrap: "wrap", alignItems: "center" }}>
            <select className="select mono" style={{ width: 95 }} value={asString(pkt.from_id)} onChange={(e) => { const n = [...packets]; n[idx] = { ...pkt, from_id: e.target.value }; setField("packets", n); }}>
              {endpoints.map((ep) => <option key={asString(ep.id)} value={asString(ep.id)}>{asString(ep.id)}</option>)}
            </select>
            <span>→</span>
            <select className="select mono" style={{ width: 95 }} value={asString(pkt.to_id)} onChange={(e) => { const n = [...packets]; n[idx] = { ...pkt, to_id: e.target.value }; setField("packets", n); }}>
              {endpoints.map((ep) => <option key={asString(ep.id)} value={asString(ep.id)}>{asString(ep.id)}</option>)}
            </select>
            <input className="input" style={{ flex: 1, minWidth: 90 }} value={asString(pkt.label)} onChange={(e) => { const n = [...packets]; n[idx] = { ...pkt, label: e.target.value }; setField("packets", n); }} placeholder="Label" />
            <input className="input mono" style={{ width: 100 }} value={asString(pkt.payload)} onChange={(e) => { const n = [...packets]; n[idx] = { ...pkt, payload: e.target.value }; setField("packets", n); }} placeholder="Payload" />
            <button type="button" className="btn btn-ghost btn-sm" disabled={packets.length <= 1} onClick={() => setField("packets", packets.filter((_, i) => i !== idx))} style={{ color: "var(--status-err)" }}><Trash2 size={13} /></button>
          </div>
        ))}
      </div>
    );
  }

  if (templateId === "comparison_scene") {
    const left = (config.left as ObjRecord) ?? { heading: "Left", points: [] };
    const right = (config.right as ObjRecord) ?? { heading: "Right", points: [] };
    const leftPts = Array.isArray(left.points) ? (left.points as string[]) : [];
    const rightPts = Array.isArray(right.points) ? (right.points as string[]) : [];
    return (
      <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
        <div className="field"><label className="field-label">Title</label><input className="input" value={asString(config.title)} onChange={(e) => setField("title", e.target.value)} /></div>
        <div className="form-grid">
          <div className="field">
            <label className="field-label">Left Heading</label>
            <input className="input" value={asString(left.heading)} onChange={(e) => setField("left", { ...left, heading: e.target.value })} />
            <label className="field-label" style={{ marginTop: 6 }}>Left Points (one per line)</label>
            <textarea className="textarea" style={{ minHeight: 90 }} value={leftPts.join("\n")} onChange={(e) => setField("left", { ...left, points: e.target.value.split("\n") })} />
          </div>
          <div className="field">
            <label className="field-label">Right Heading</label>
            <input className="input" value={asString(right.heading)} onChange={(e) => setField("right", { ...right, heading: e.target.value })} />
            <label className="field-label" style={{ marginTop: 6 }}>Right Points (one per line)</label>
            <textarea className="textarea" style={{ minHeight: 90 }} value={rightPts.join("\n")} onChange={(e) => setField("right", { ...right, points: e.target.value.split("\n") })} />
          </div>
        </div>
        <div className="field"><label className="field-label">Verdict / Takeaway (optional)</label><input className="input" value={asString(config.verdict)} onChange={(e) => setField("verdict", e.target.value)} /></div>
      </div>
    );
  }

  if (templateId === "timeline_scene") {
    const events = asArray(config.events);
    return (
      <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
        <div className="field"><label className="field-label">Timeline Title</label><input className="input" value={asString(config.title)} onChange={(e) => setField("title", e.target.value)} /></div>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <span className="field-label">Milestones ({events.length})</span>
          <button type="button" className="btn btn-sm" onClick={() => setField("events", [...events, { date: "2026", label: "Milestone", detail: "" }])}><Plus size={13} /> Add Event</button>
        </div>
        {events.map((ev, idx) => (
          <div key={idx} style={{ background: "var(--bg-input)", border: "1px solid var(--border-subtle)", borderRadius: "var(--radius-md)", padding: 8, display: "flex", flexDirection: "column", gap: 6 }}>
            <div style={{ display: "flex", gap: 6 }}>
              <input className="input mono" style={{ width: 90 }} value={asString(ev.date)} onChange={(e) => { const n = [...events]; n[idx] = { ...ev, date: e.target.value }; setField("events", n); }} placeholder="Year" />
              <input className="input" style={{ flex: 1 }} value={asString(ev.label)} onChange={(e) => { const n = [...events]; n[idx] = { ...ev, label: e.target.value }; setField("events", n); }} placeholder="Milestone label" />
              <button type="button" className="btn btn-ghost btn-sm" disabled={events.length <= 2} onClick={() => setField("events", events.filter((_, i) => i !== idx))} style={{ color: "var(--status-err)" }}><Trash2 size={13} /></button>
            </div>
            <input className="input" value={asString(ev.detail)} onChange={(e) => { const n = [...events]; n[idx] = { ...ev, detail: e.target.value }; setField("events", n); }} placeholder="Detail (optional)" />
          </div>
        ))}
      </div>
    );
  }

  if (templateId === "summary_scene") {
    const takeaways = asArray(config.takeaways);
    return (
      <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
        <div className="form-grid">
          <div className="field"><label className="field-label">Title</label><input className="input" value={asString(config.title)} onChange={(e) => setField("title", e.target.value)} /></div>
          <div className="field"><label className="field-label">Subtitle</label><input className="input" value={asString(config.subtitle)} onChange={(e) => setField("subtitle", e.target.value)} /></div>
        </div>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <span className="field-label">Takeaways ({takeaways.length})</span>
          <button type="button" className="btn btn-sm" onClick={() => setField("takeaways", [...takeaways, { title: "Takeaway", detail: "" }])}><Plus size={13} /> Add Takeaway</button>
        </div>
        {takeaways.map((tk, idx) => (
          <div key={idx} style={{ background: "var(--bg-input)", border: "1px solid var(--border-subtle)", borderRadius: "var(--radius-md)", padding: 8, display: "flex", flexDirection: "column", gap: 6 }}>
            <div style={{ display: "flex", gap: 6 }}>
              <input className="input" style={{ flex: 1 }} value={asString(tk.title)} onChange={(e) => { const n = [...takeaways]; n[idx] = { ...tk, title: e.target.value }; setField("takeaways", n); }} placeholder="Takeaway title" />
              <button type="button" className="btn btn-ghost btn-sm" disabled={takeaways.length <= 1} onClick={() => setField("takeaways", takeaways.filter((_, i) => i !== idx))} style={{ color: "var(--status-err)" }}><Trash2 size={13} /></button>
            </div>
            <input className="input" value={asString(tk.detail)} onChange={(e) => { const n = [...takeaways]; n[idx] = { ...tk, detail: e.target.value }; setField("takeaways", n); }} placeholder="Supporting detail (optional)" />
          </div>
        ))}
        <div className="field"><label className="field-label">Closing CTA (optional)</label><input className="input" value={asString(config.cta)} onChange={(e) => setField("cta", e.target.value)} /></div>
      </div>
    );
  }

  if (templateId.startsWith("voxel_")) {
    const scalarEntries = Object.entries(config).filter(
      ([k, v]) =>
        k !== "camera_motion" &&
        (typeof v === "string" || typeof v === "number" || typeof v === "boolean")
    );
    const complexKeys = Object.entries(config)
      .filter(([, v]) => v !== null && typeof v === "object")
      .map(([k]) => k);

    const prettyLabel = (key: string) =>
      key
        .replace(/_/g, " ")
        .replace(/\b\w/g, (c) => c.toUpperCase());

    return (
      <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
        <div className="form-grid">
          {scalarEntries.map(([key, val]) => {
            if (typeof val === "boolean") {
              return (
                <label
                  key={key}
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: 8,
                    fontSize: 12.5,
                    color: "var(--text-secondary)",
                    padding: "6px 10px",
                    borderRadius: "var(--radius-md)",
                    background: "var(--bg-input)",
                    border: "1px solid var(--border-subtle)",
                    cursor: "pointer",
                  }}
                >
                  <input
                    type="checkbox"
                    checked={val}
                    onChange={(e) => setField(key, e.target.checked)}
                    style={{ accentColor: "var(--accent)" }}
                  />
                  {prettyLabel(key)}
                </label>
              );
            }
            if (typeof val === "number") {
              return (
                <div key={key} className="field">
                  <label className="field-label">{prettyLabel(key)}</label>
                  <input
                    type="number"
                    className="input mono"
                    value={val}
                    onChange={(e) => setField(key, Number(e.target.value) || 0)}
                  />
                </div>
              );
            }
            return (
              <div
                key={key}
                className={`field${key === "title" || key === "footer_note" || key === "verdict" || key === "caption" || key === "subtitle" ? " full" : ""}`}
              >
                <label className="field-label">{prettyLabel(key)}</label>
                <input
                  className="input"
                  value={String(val)}
                  onChange={(e) => setField(key, e.target.value)}
                />
              </div>
            );
          })}
        </div>
        {complexKeys.length > 0 && (
          <div className="field-hint">
            Nested lists/objects ({complexKeys.map((k) => prettyLabel(k)).join(", ")}) can be
            customized in <strong>Advanced JSON</strong>.
          </div>
        )}
      </div>
    );
  }

  return (
    <div className="field-hint">
      No structured editor registered for template <code className="mono">{templateId}</code>.
    </div>
  );
}
