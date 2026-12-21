"use client";

import React, { useState } from "react";
import { CheckCircle2, Fan, Lightbulb, User } from "lucide-react";
import type { ApplianceState, PredictionPayload, SensorSnapshot, TransitionEvent } from "@/types/api";

type Node = "occupancy" | "temp" | "humidity" | "light" | "co2" | "fan" | "lamp";

interface RoomTwinProps {
  snapshot?: SensorSnapshot | null;
  prediction?: PredictionPayload | null;
  appliance: ApplianceState;
  events: TransitionEvent[];
  stepLabel?: string;
}

/**
 * 2D digital twin of the replayed room. Sensor nodes are DATASET CHANNELS (UCI columns), not hardware.
 * Fan and light are VIRTUAL devices driven by the deterministic policy. Occupancy shown is the model's
 * t+10 min forecast, never a live reading.
 */
export function RoomTwin({ snapshot, prediction, appliance, events, stepLabel }: RoomTwinProps) {
  const [active, setActive] = useState<Node>("occupancy");
  const occupied = prediction?.predicted_occupancy === 1;
  const hasData = !!snapshot;
  const latest = [...events].reverse().slice(0, 3);

  const details: Record<Node, string> = {
    occupancy: prediction
      ? `Forecast at t+${prediction.prediction_horizon_minutes} min: ${occupied ? "OCCUPIED" : "VACANT"} (confidence ${(prediction.occupancy_probability * 100).toFixed(1)}%). Model output, not a live sensor.`
      : "Step the replay to see the occupancy forecast.",
    temp: snapshot && prediction
      ? `Recorded ${snapshot.temperature.toFixed(2)} °C. Forecast t+10 min: ${prediction.forecast_temperature.toFixed(2)} °C. The fan policy uses the forecast with hysteresis.`
      : "Dataset channel: Temperature (°C).",
    humidity: snapshot && prediction
      ? `Recorded ${snapshot.humidity.toFixed(2)} %. Forecast t+10 min: ${prediction.forecast_humidity.toFixed(2)} %.`
      : "Dataset channel: Relative humidity (%).",
    light: snapshot
      ? `Recorded ${snapshot.light.toFixed(1)} lux. The light rule turns ON only if occupancy is predicted and lux is below the configured threshold.`
      : "Dataset channel: ambient light (lux).",
    co2: snapshot ? `Recorded ${snapshot.co2.toFixed(0)} ppm CO₂ (correlational occupancy signal).` : "Dataset channel: CO₂ (ppm).",
    fan: `Virtual fan is ${appliance.fan_on ? "ON" : "OFF"}${appliance.fan_last_switched_at ? ` (last switched ${appliance.fan_last_switched_at})` : ""}.`,
    lamp: `Virtual light is ${appliance.light_on ? "ON" : "OFF"}${appliance.light_last_switched_at ? ` (last switched ${appliance.light_last_switched_at})` : ""}.`,
  };

  const chip = (n: Node, x: number, y: number, label: string, value: string, color: string) => (
    <g transform={`translate(${x},${y})`} className="cursor-pointer" onClick={() => setActive(n)}>
      <rect x="-62" y="-20" width="124" height="40" rx="8" fill="#0b1426"
        stroke={active === n ? color : "#1e3358"} strokeWidth={active === n ? 2.5 : 1.5} />
      <text x="-52" y="-4" fill="#64748b" fontSize="10" fontFamily="monospace">{label}</text>
      <text x="-52" y="12" fill={color} fontSize="13" fontFamily="monospace" fontWeight="bold">{value}</text>
    </g>
  );

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
      <div className="lg:col-span-2 bg-slate-900 border border-slate-800 rounded-xl p-4">
        <div className="flex items-center justify-between mb-2">
          <h3 className="text-sm font-semibold text-slate-200">Room Digital Twin</h3>
          <span className="text-[10px] font-mono text-sky-400 border border-sky-500/20 bg-sky-500/10 rounded px-2 py-0.5">
            DATASET REPLAY / SIMULATION{stepLabel ? ` • ${stepLabel}` : ""}
          </span>
        </div>
        <div className="relative rounded-lg border border-slate-800 bg-slate-950 overflow-hidden">
          {appliance.light_on && <div className="absolute inset-0 bg-amber-400/10 pointer-events-none transition-opacity duration-500" />}
          <svg viewBox="0 0 800 440" className="w-full h-auto" role="img" aria-label="Room floorplan digital twin">
            <rect x="30" y="30" width="740" height="380" rx="14" fill="#081020" stroke="#253a66" strokeWidth="4" />
            <rect x="90" y="26" width="70" height="8" rx="3" fill="#06b6d4" />
            <text x="90" y="20" fill="#06b6d4" fontSize="10" fontFamily="monospace">ENTRY</text>
            <rect x="110" y="190" width="170" height="110" rx="8" fill="#0c162b" stroke="#1c2f54" strokeWidth="2" />
            <rect x="520" y="190" width="170" height="110" rx="8" fill="#0c162b" stroke="#1c2f54" strokeWidth="2" />

            {/* occupancy forecast marker */}
            <g transform="translate(195,245)" className="cursor-pointer" onClick={() => setActive("occupancy")}>
              <circle r="26" fill={occupied ? "rgba(16,185,129,.2)" : "rgba(100,116,139,.1)"}
                stroke={occupied ? "#10b981" : "#475569"} strokeWidth={active === "occupancy" ? 3 : 2} />
              <circle r="11" fill={occupied ? "#10b981" : "#475569"} />
              <text x="-52" y="46" fill={occupied ? "#34d399" : "#64748b"} fontSize="10" fontFamily="monospace">
                {!prediction ? "NO FORECAST YET" : occupied ? "FORECAST: OCCUPIED" : "FORECAST: VACANT"}
              </text>
            </g>

            {/* virtual light (ceiling) */}
            <g transform="translate(400,95)" className="cursor-pointer" onClick={() => setActive("lamp")}>
              <circle r="30" fill={appliance.light_on ? "rgba(251,191,36,.25)" : "rgba(30,41,59,.4)"}
                stroke={appliance.light_on ? "#fbbf24" : "#334155"} strokeWidth={active === "lamp" ? 3 : 2} />
              <circle r="10" fill={appliance.light_on ? "#fbbf24" : "#475569"} />
              <text x="-38" y="50" fill="#94a3b8" fontSize="10" fontFamily="monospace">VIRTUAL LIGHT {appliance.light_on ? "ON" : "OFF"}</text>
            </g>

            {/* virtual fan (wall) */}
            <g transform="translate(655,95)" className="cursor-pointer" onClick={() => setActive("fan")}>
              <circle r="32" fill="rgba(15,23,42,.8)" stroke={appliance.fan_on ? "#22d3ee" : "#334155"} strokeWidth={active === "fan" ? 3 : 2} />
              <g style={{
                transformBox: "fill-box", transformOrigin: "center",
                animation: appliance.fan_on ? "spin 1.2s linear infinite" : "none",
              }}>
                <path d="M0 -24 Q10 -10 0 0 Q-10 -10 0 -24Z M24 0 Q10 10 0 0 Q10 -10 24 0Z M0 24 Q-10 10 0 0 Q10 10 0 24Z M-24 0 Q-10 -10 0 0 Q-10 10 -24 0Z"
                  fill={appliance.fan_on ? "#22d3ee" : "#475569"} />
              </g>
              <text x="-36" y="54" fill="#94a3b8" fontSize="10" fontFamily="monospace">VIRTUAL FAN {appliance.fan_on ? "ON" : "OFF"}</text>
            </g>

            {chip("temp", 130, 365, "TEMP (dataset)", hasData ? `${snapshot!.temperature.toFixed(2)} °C` : "-", "#22d3ee")}
            {chip("humidity", 270, 365, "HUMIDITY (dataset)", hasData ? `${snapshot!.humidity.toFixed(1)} %` : "-", "#38bdf8")}
            {chip("light", 410, 365, "LIGHT (dataset)", hasData ? `${snapshot!.light.toFixed(0)} lux` : "-", "#fbbf24")}
            {chip("co2", 550, 365, "CO₂ (dataset)", hasData ? `${snapshot!.co2.toFixed(0)} ppm` : "-", "#a78bfa")}
          </svg>
          <style>{`@keyframes spin{to{transform:rotate(360deg)}}`}</style>
        </div>
        <p className="mt-2 text-[11px] text-slate-400 flex items-start gap-1.5">
          <User className="w-3.5 h-3.5 mt-0.5 shrink-0" />
          <span>{details[active]}</span>
        </p>
      </div>

      <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-3">
        <h3 className="text-sm font-semibold text-slate-200">Decision Pipeline (latest transitions)</h3>
        {latest.length === 0 && <p className="text-[11px] text-slate-500">No device transitions yet. Step or start the replay.</p>}
        {latest.map((e, i) => {
          const Icon = e.device === "fan" ? Fan : Lightbulb;
          return (
            <div key={`${e.timestamp}-${e.device}-${i}`} className="bg-slate-950 border border-slate-800 rounded-lg p-2.5 text-[11px] space-y-1.5">
              <div className="flex items-center gap-1.5 text-slate-200 font-semibold">
                <Icon className="w-3.5 h-3.5 text-sky-400" />
                {e.device.toUpperCase()} → {e.new_state ? "ON" : "OFF"}
                <span className="ml-auto font-mono text-slate-500">{e.timestamp.replace("T", " ")}</span>
              </div>
              {["Requested: policy decision", "Accepted: switching-interval / hysteresis rules passed", `Applied: virtual ${e.device} is now ${e.new_state ? "ON" : "OFF"}`].map((s, k) => (
                <div key={k} className="flex items-center gap-1.5 text-emerald-300">
                  <CheckCircle2 className="w-3 h-3 shrink-0" />
                  <span>{s}</span>
                </div>
              ))}
              <p className="text-slate-400 leading-snug">{e.decision_reason}</p>
            </div>
          );
        })}
        <p className="text-[10px] text-slate-500 leading-snug">
          The three stages happen within one simulated timestamp. This visualises the policy pipeline; it is not a hardware acknowledgement.
        </p>
      </div>
    </div>
  );
}
