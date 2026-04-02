"use client";
import { useEffect, useRef, useState } from "react";

const API_BASE_URL = "http://localhost:8000";

type Metrics = {
  ear: number;
  mar: number;
  pitch: number;
  score: number;
};

type SessionHistory = {
  id: number;
  started_at: string;
  ended_at: string | null;
  csv_path: string;
  sample_count: number;
  min_score: number | null;
  max_score: number | null;
  latest_score: number | null;
  average_score: number | null;
};

function HistoryPanel({
  history,
  historyLoading,
}: {
  history: SessionHistory[];
  historyLoading: boolean;
}) {
  const formatDateTime = (value: string | null) => {
    if (!value) return "Running";
    return new Date(value).toLocaleString();
  };

  return (
    <div className="bg-gray-900 p-6 rounded-xl shadow-2xl border border-gray-800">
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-xl font-semibold text-gray-400">Saved Sessions</h2>
        <span className="text-sm text-gray-500">Recent history</span>
      </div>

      {historyLoading ? (
        <div className="text-gray-500">Loading session history...</div>
      ) : history.length === 0 ? (
        <div className="text-gray-500">No sessions saved yet. Start monitoring to create one.</div>
      ) : (
        <div className="space-y-4 max-h-[32rem] overflow-y-auto pr-1">
          {history.map((session) => (
            <div key={session.id} className="rounded-xl border border-gray-800 bg-black/30 p-4">
              <div className="flex items-center justify-between gap-4">
                <div>
                  <div className="text-sm text-gray-500">Session #{session.id}</div>
                  <div className="font-semibold text-white">{formatDateTime(session.started_at)}</div>
                </div>
                <div className="text-right">
                  <div className="text-sm text-gray-500">Latest Score</div>
                  <div className="text-2xl font-black text-cyan-400">
                    {session.latest_score ?? "--"}
                  </div>
                </div>
              </div>

              <div className="mt-4 grid grid-cols-2 gap-3 text-sm">
                <div className="rounded-lg bg-gray-950 p-3">
                  <div className="text-gray-500">Samples</div>
                  <div className="mt-1 text-lg font-semibold">{session.sample_count}</div>
                </div>
                <div className="rounded-lg bg-gray-950 p-3">
                  <div className="text-gray-500">Average</div>
                  <div className="mt-1 text-lg font-semibold">{session.average_score ?? "--"}</div>
                </div>
                <div className="rounded-lg bg-gray-950 p-3">
                  <div className="text-gray-500">Minimum</div>
                  <div className="mt-1 text-lg font-semibold">{session.min_score ?? "--"}</div>
                </div>
                <div className="rounded-lg bg-gray-950 p-3">
                  <div className="text-gray-500">Ended</div>
                  <div className="mt-1 text-sm font-semibold">{formatDateTime(session.ended_at)}</div>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default function Dashboard() {
  const [metrics, setMetrics] = useState<Metrics>({ ear: 0, mar: 0, pitch: 0, score: 100 });
  const [history, setHistory] = useState<SessionHistory[]>([]);
  const [isMonitoring, setIsMonitoring] = useState(true);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [audioEnabled, setAudioEnabled] = useState(false);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  useEffect(() => {
    audioRef.current = new Audio("/mixkit-alert-alarm-1005.wav");
    audioRef.current.loop = true;
    audioRef.current.preload = "auto";
  }, []);

  useEffect(() => {
    const enableAudio = async () => {
      if (!audioRef.current || audioEnabled) return;

      try {
        audioRef.current.volume = 0;
        await audioRef.current.play();
        audioRef.current.pause();
        audioRef.current.currentTime = 0;
        audioRef.current.volume = 1;
        setAudioEnabled(true);
      } catch (error) {
        console.error("Audio unlock failed:", error);
      }
    };

    const unlockAudio = () => {
      void enableAudio();
    };

    window.addEventListener("pointerdown", unlockAudio);
    window.addEventListener("keydown", unlockAudio);

    return () => {
      window.removeEventListener("pointerdown", unlockAudio);
      window.removeEventListener("keydown", unlockAudio);
    };
  }, [audioEnabled]);

  useEffect(() => {
    let isMounted = true;

    const loadHistory = async () => {
      try {
        const response = await fetch(`${API_BASE_URL}/history`);
        if (!response.ok) {
          throw new Error("History request failed");
        }

        const data: SessionHistory[] = await response.json();
        if (isMounted) {
          setHistory(data);
        }
      } catch (error) {
        console.error("Error fetching history:", error);
      } finally {
        if (isMounted) {
          setHistoryLoading(false);
        }
      }
    };

    loadHistory();
    const interval = setInterval(loadHistory, 5000);

    return () => {
      isMounted = false;
      clearInterval(interval);
    };
  }, []);

  useEffect(() => {
    if (!isMonitoring) return;

    const interval = setInterval(() => {
      fetch(`${API_BASE_URL}/metrics`)
        .then((res) => {
          if (!res.ok) throw new Error("Network response was not ok");
          return res.json();
        })
        .then((data: Metrics) => {
          setMetrics(data);

          const eyesAreOpen = data.ear >= 0.25;
          const shouldAlert = data.score === 0 && !eyesAreOpen;

          if (shouldAlert && audioRef.current && audioEnabled) {
            audioRef.current.play().catch((error) => console.error("Audio play failed:", error));
          } else if (audioRef.current) {
            audioRef.current.pause();
            audioRef.current.currentTime = 0;
          }
        })
        .catch((err) => console.error("Error fetching metrics:", err));
    }, 500);

    return () => clearInterval(interval);
  }, [audioEnabled, isMonitoring]);

  const getScoreColor = (score: number) => {
    if (score > 70) return "bg-green-500";
    if (score > 40) return "bg-yellow-500";
    return "bg-red-600 animate-pulse";
  };

  return (
    <main className="min-h-screen bg-gray-950 text-white p-8 font-sans">
      <div className="flex justify-between items-center mb-8">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Driver Fatigue Analytics</h1>
          <div className="mt-2 text-sm text-gray-400">
            Alarm sound: {audioEnabled ? "enabled" : "click anywhere once to enable"}
          </div>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={async () => {
              if (!audioEnabled && audioRef.current) {
                try {
                  audioRef.current.volume = 0;
                  await audioRef.current.play();
                  audioRef.current.pause();
                  audioRef.current.currentTime = 0;
                  audioRef.current.volume = 1;
                  setAudioEnabled(true);
                } catch (error) {
                  console.error("Audio unlock failed:", error);
                }
              }
              setIsMonitoring(!isMonitoring);
            }}
            className={`px-6 py-2 rounded-lg font-bold transition-all ${isMonitoring ? "bg-red-500 hover:bg-red-600" : "bg-blue-600 hover:bg-blue-700"}`}
          >
            {isMonitoring ? "Stop Monitoring" : "Start Monitoring"}
          </button>
          <button
            onClick={async () => {
              if (!audioRef.current) return;

              try {
                if (!audioEnabled) {
                  audioRef.current.volume = 0;
                  await audioRef.current.play();
                  audioRef.current.pause();
                  audioRef.current.currentTime = 0;
                  audioRef.current.volume = 1;
                  setAudioEnabled(true);
                }

                audioRef.current.currentTime = 0;
                await audioRef.current.play();
                window.setTimeout(() => {
                  if (audioRef.current) {
                    audioRef.current.pause();
                    audioRef.current.currentTime = 0;
                  }
                }, 1500);
              } catch (error) {
                console.error("Audio test failed:", error);
              }
            }}
            className="px-4 py-2 rounded-lg font-bold transition-all bg-emerald-600 hover:bg-emerald-700"
          >
            Test Alarm
          </button>
        </div>
      </div>

      {isMonitoring ? (
        <div className="grid grid-cols-1 gap-8 xl:grid-cols-4">
          <div className="xl:col-span-2 bg-gray-900 rounded-xl overflow-hidden shadow-2xl border border-gray-800">
            <div className="p-4 bg-black border-b border-gray-800 font-semibold text-gray-400 flex items-center gap-2">
              <div className="w-2 h-2 rounded-full bg-red-500 animate-pulse"></div>
              Live Camera Feed
            </div>
            <img
              src={`${API_BASE_URL}/video_feed`}
              alt="Video Feed"
              className="w-full h-auto object-cover"
            />
          </div>

          <div className="flex flex-col gap-6">
            <div className="bg-gray-900 p-6 rounded-xl shadow-2xl border border-gray-800">
              <h2 className="text-xl font-semibold mb-2 text-gray-400">System Status</h2>
              <div className="text-6xl font-black mb-4">{metrics.score}</div>
              <div className="w-full bg-gray-800 rounded-full h-4">
                <div
                  className={`h-4 rounded-full transition-all duration-300 ${getScoreColor(metrics.score)}`}
                  style={{ width: `${metrics.score}%` }}
                ></div>
              </div>
              {metrics.score === 0 && metrics.ear < 0.25 && (
                <div className="mt-4 text-red-500 font-bold uppercase text-lg animate-bounce">
                  Critical: Wake Up!
                </div>
              )}
            </div>

            <div className="bg-gray-900 p-6 rounded-xl shadow-2xl border border-gray-800 flex-grow">
              <h2 className="text-xl font-semibold mb-6 text-gray-400">Raw Signals</h2>
              <div className="space-y-6">
                <div className="flex justify-between items-center border-b border-gray-800 pb-2">
                  <span className="text-gray-400">Blink (EAR)</span>
                  <span className="text-2xl font-mono">{metrics.ear.toFixed(2)}</span>
                </div>
                <div className="flex justify-between items-center border-b border-gray-800 pb-2">
                  <span className="text-gray-400">Yawn (MAR)</span>
                  <span className="text-2xl font-mono">{metrics.mar.toFixed(2)}</span>
                </div>
                <div className="flex justify-between items-center border-b border-gray-800 pb-2">
                  <span className="text-gray-400">Head Drop (Pitch)</span>
                  <span className="text-2xl font-mono">{metrics.pitch.toFixed(1)} deg</span>
                </div>
              </div>
            </div>
          </div>

          <HistoryPanel history={history} historyLoading={historyLoading} />
        </div>
      ) : (
        <div className="grid gap-8 xl:grid-cols-[1.2fr_0.8fr]">
          <div className="flex items-center justify-center h-[60vh] text-gray-500 text-xl border-2 border-dashed border-gray-800 rounded-xl">
            Monitoring is paused. Click Start Monitoring to resume live tracking.
          </div>

          <HistoryPanel history={history} historyLoading={historyLoading} />
        </div>
      )}
    </main>
  );
}
