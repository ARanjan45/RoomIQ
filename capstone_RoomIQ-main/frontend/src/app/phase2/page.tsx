"use client";

import React, { useEffect, useState } from "react";
import { AlertTriangle, FlaskConical, Zap, ShieldAlert } from "lucide-react";
import { ConnectionAlert } from "@/components/common/ConnectionAlert";
import { api } from "@/lib/api";
import type {
  Phase2Anomalies,
  Phase2ClassMetrics,
  Phase2ModelComparison,
  Phase2PolicyComparison,
  Phase2RegressionSplit,
  PolicyRow,
} from "@/types/api";

const SPLITS = ["val", "test1", "test2"] as const;
const f4 = (n: number) => n.toFixed(4);

function Section({ icon, title, children }: { icon: React.ReactNode; title: string; children: React.ReactNode }) {
  return (
    <section className="bg-slate-900 border border-slate-800 rounded-xl p-6 space-y-4 text-xs">
      <div className="flex items-center gap-2 pb-3 border-b border-slate-800">
        {icon}
        <h2 className="text-sm font-bold text-slate-100">{title}</h2>
      </div>
      {children}
    </section>
  );
}

function ErrorNote({ msg }: { msg: string }) {
  return (
    <div className="flex items-start gap-2 text-amber-300 bg-amber-950/30 border border-amber-800/50 rounded-lg p-3">
      <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
      <span>{msg}</span>
    </div>
  );
}

function RegressionTable({ title, unit, data }: { title: string; unit: string; data: Phase2ModelComparison["temperature"] }) {
  return (
    <div>
      <h3 className="font-semibold text-slate-200 mb-2">{title} (MAE / RMSE, {unit})</h3>
      <div className="overflow-x-auto">
        <table className="w-full font-mono text-[11px]">
          <thead className="text-slate-500 text-left">
            <tr><th className="py-1">Split</th><th>Persistence</th><th>Phase-1 RF</th><th>Phase-2 trend-delta</th><th>Beats persistence (MAE)</th></tr>
          </thead>
          <tbody className="text-slate-300">
            {SPLITS.map((sp) => {
              const r = data[sp] as Phase2RegressionSplit;
              const beat = r.v2.mae < r.persistence.mae;
              return (
                <tr key={sp} className="border-t border-slate-800">
                  <td className="py-1.5">{sp}</td>
                  <td>{f4(r.persistence.mae)} / {f4(r.persistence.rmse)}</td>
                  <td className="text-rose-300">{f4(r.rf_v1.mae)} / {f4(r.rf_v1.rmse)}</td>
                  <td className="text-emerald-300 font-bold">{f4(r.v2.mae)} / {f4(r.v2.rmse)}</td>
                  <td className={beat ? "text-emerald-400" : "text-amber-400"}>{beat ? "yes" : "no"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function PolicyTable({ rows, showComfort }: { rows: PolicyRow[]; showComfort: "light" | "fan" }) {
  const max = Math.max(...rows.map((r) => r.energy_proxy_kwh), 0.0001);
  return (
    <div className="overflow-x-auto">
      <table className="w-full font-mono text-[11px]">
        <thead className="text-slate-500 text-left">
          <tr>
            <th className="py-1">Strategy</th><th>ON %</th><th>Switches</th><th>Shortest gap (min)</th>
            {showComfort === "light" ? <><th>ON while vacant (min)</th><th>Occupied but OFF (min)</th></> : <th>Hot but fan OFF (min)</th>}
            <th>Energy proxy (kWh)</th>
          </tr>
        </thead>
        <tbody className="text-slate-300">
          {rows.map((r) => (
            <tr key={r.strategy} className="border-t border-slate-800">
              <td className="py-1.5 pr-2 font-sans">{r.strategy}</td>
              <td>{r.on_percent.toFixed(1)}</td>
              <td>{r.switches}</td>
              <td>{r.shortest_gap_minutes == null || Number.isNaN(r.shortest_gap_minutes) ? "-" : r.shortest_gap_minutes}</td>
              {showComfort === "light"
                ? <><td>{r.on_while_vacant_minutes}</td><td>{r.occupied_while_off_minutes}</td></>
                : <td>{r.hot_but_fan_off_minutes}</td>}
              <td className="min-w-32">
                <div className="flex items-center gap-2">
                  <div className="h-2 rounded bg-sky-500/70" style={{ width: `${(r.energy_proxy_kwh / max) * 70}px` }} />
                  <span>{r.energy_proxy_kwh.toFixed(2)}</span>
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function Phase2Page() {
  const [models, setModels] = useState<Phase2ModelComparison | null>(null);
  const [policy, setPolicy] = useState<Phase2PolicyComparison | null>(null);
  const [anom, setAnom] = useState<Phase2Anomalies | null>(null);
  const [errs, setErrs] = useState<Record<string, string>>({});

  useEffect(() => {
    const ctl = new AbortController();
    const grab = <T,>(key: string, p: Promise<T>, set: (v: T) => void) =>
      p.then(set).catch((e: Error) => setErrs((prev) => ({ ...prev, [key]: e.message })));
    grab("models", api.getPhase2ModelComparison(ctl.signal), setModels);
    grab("policy", api.getPhase2PolicyComparison(ctl.signal), setPolicy);
    grab("anom", api.getPhase2Anomalies(ctl.signal), setAnom);
    return () => ctl.abort();
  }, []);

  return (
    <div className="space-y-8 max-w-5xl mx-auto">
      <ConnectionAlert />
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
        <div className="flex items-center gap-2 mb-1">
          <FlaskConical className="w-5 h-5 text-violet-400" />
          <h1 className="text-xl font-bold text-slate-100">Phase 2 Lab</h1>
        </div>
        <p className="text-xs text-slate-400">
          Improved models, policy comparison and anomaly detection. Everything below is read from backend report files
          generated by real runs on the UCI dataset replay. Energy values are assumption-based proxies, not measurements.
        </p>
      </div>

      <Section icon={<FlaskConical className="w-4 h-4 text-violet-400" />} title="1. Model improvements (selection on validation only)">
        {errs.models && <ErrorNote msg={errs.models} />}
        {models && (
          <>
            <RegressionTable title="Temperature, 10-min forecast" unit="°C" data={models.temperature} />
            <RegressionTable title="Humidity, 10-min forecast" unit="%" data={models.humidity} />
            <div>
              <h3 className="font-semibold text-slate-200 mb-2">
                Occupancy, t+10 min (HistGB threshold {(models.occupancy.threshold as number).toFixed(2)} tuned on validation)
              </h3>
              <table className="w-full font-mono text-[11px]">
                <thead className="text-slate-500 text-left"><tr><th className="py-1">Split</th><th>Model</th><th>Precision</th><th>Recall</th><th>F1</th></tr></thead>
                <tbody className="text-slate-300">
                  {SPLITS.flatMap((sp) => {
                    const block = models.occupancy[sp] as Record<string, Phase2ClassMetrics>;
                    return Object.entries(block).map(([name, m]) => (
                      <tr key={sp + name} className="border-t border-slate-800">
                        <td className="py-1.5">{sp}</td><td>{name}</td><td>{f4(m.precision)}</td><td>{f4(m.recall)}</td>
                        <td className={name.includes("Phase-2") ? "text-emerald-300 font-bold" : ""}>{f4(m.f1)}</td>
                      </tr>
                    ));
                  })}
                </tbody>
              </table>
            </div>
          </>
        )}
      </Section>

      <Section icon={<Zap className="w-4 h-4 text-amber-400" />} title="2. Control policy comparison and energy proxy (Test Set 2 replay)">
        {errs.policy && <ErrorNote msg={errs.policy} />}
        {policy && (
          <>
            <p className="text-slate-400">{policy.assumptions.note} Assumed rated power: light {policy.assumptions.light_rated_watts} W, fan {policy.assumptions.fan_rated_watts} W.</p>
            <h3 className="font-semibold text-slate-200">Fan</h3>
            <PolicyTable rows={policy.fan} showComfort="fan" />
            <h3 className="font-semibold text-slate-200">Light (lux-threshold sweep)</h3>
            <PolicyTable rows={policy.light} showComfort="light" />
            <ErrorNote msg={policy.caveat} />
          </>
        )}
      </Section>

      <Section icon={<ShieldAlert className="w-4 h-4 text-rose-400" />} title="3. Sensor anomaly detection (unsupervised)">
        {errs.anom && <ErrorNote msg={errs.anom} />}
        {anom && (
          <>
            <p className="text-slate-400">{anom.method}</p>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3 font-mono">
              {Object.entries(anom.splits).filter(([k]) => k !== "train").map(([k, v]) => (
                <div key={k} className="bg-slate-950 p-3 rounded-lg border border-slate-800">
                  <span className="text-[10px] text-slate-500 block">{k.toUpperCase()}</span>
                  <span className="text-sm font-bold text-slate-200">{v.flag_rate_percent.toFixed(2)}% minutes flagged</span>
                  <span className="text-[10px] text-slate-400 block mt-1">{v.episodes} episodes of {v.rows.toLocaleString()} rows</span>
                </div>
              ))}
            </div>
            <ErrorNote msg={anom.distribution_shift_note} />
            <p className="text-slate-400">
              Synthetic injection check (recall on jumps added to a copy of the data):{" "}
              {anom.synthetic_injection_tests.map((t) => `${t.jump_size_in_level_std}σ-level jump → ${(t.recall * 100).toFixed(0)}%`).join(", ")}.
              {" "}{anom.label_note}
            </p>
            <h3 className="font-semibold text-slate-200">Top Test Set 2 episodes</h3>
            <table className="w-full font-mono text-[11px]">
              <thead className="text-slate-500 text-left"><tr><th className="py-1">Start</th><th>Minutes</th><th>Driver</th><th>Peak score</th></tr></thead>
              <tbody className="text-slate-300">
                {anom.splits.test2.top_episodes.slice(0, 6).map((e) => (
                  <tr key={e.start} className="border-t border-slate-800">
                    <td className="py-1.5">{e.start}</td><td>{e.minutes_flagged}</td><td>{e.driver}</td><td>{e.peak_score.toFixed(1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </>
        )}
      </Section>
    </div>
  );
}
