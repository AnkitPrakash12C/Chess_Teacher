"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import type { RefObject } from "react";
import { Chessboard } from "react-chessboard";
import { Chess } from "chess.js";
import type { Square } from "chess.js";

/* ------------------------------------------------------------------ types */
type Color = "w" | "b";
type Difficulty = "easy" | "medium" | "hard" | "expert";
type SideChoice = "white" | "black" | "random";
type Busy = "move" | "ai" | "new" | null;
type Tab = "teacher" | "moves" | "review";
type ClassKey = "brilliant" | "great" | "best" | "good" | "inaccuracy" | "mistake" | "blunder";

interface Evaluation {
  cp: number;
  mate: number | null;
  win_prob_white: number;
}
interface MoveRecord {
  ply: number;
  mover: Color;
  is_ai: boolean;
  san: string;
  uci: string;
  classification: ClassKey | "";
  loss: number;
  best_san: string;
  eval_cp: number;
  win_prob_white: number;
}
interface GameView {
  game_id: string;
  fen: string;
  turn: Color;
  player_color: Color;
  difficulty: Difficulty;
  difficulty_label: string;
  status: "active" | "checkmate" | "stalemate" | "draw" | "resigned";
  result: string;
  status_text: string;
  in_check: boolean;
  last_move: { from: Square; to: Square } | null;
  moves: MoveRecord[];
  evaluation: Evaluation;
  pgn: string;
}
interface ChatMsg {
  id: number;
  role: "user" | "assistant";
  kind: string;
  content: string;
  created_at: string;
}
interface ClassMeta {
  key: ClassKey;
  label: string;
  symbol: string;
  color: string;
  description: string;
}
interface MoveResult {
  state: GameView;
  move: {
    san: string;
    uci: string;
    from: Square;
    to: Square;
    classification: ClassMeta;
    loss: number;
    best_san: string;
    best_uci: string;
    win_prob_before: number;
    win_prob_after: number;
  };
  chat: ChatMsg[];
}
interface HintPayload {
  from: Square;
  to: Square;
  uci: string;
  san: string;
  piece: string;
  explanation: string;
  evaluation: { cp: number; mover_cp: number; mate: number | null; win_prob_white: number };
  alternatives: { san: string; uci: string; cp: number }[];
  chat?: ChatMsg[];
}
interface ReviewPayload {
  accuracy: number;
  counts: Record<ClassKey, number>;
  series: { ply: number; win_prob_white: number }[];
  key_moments: { ply: number; move_number: number; san: string; classification: ClassKey; loss: number; best_san: string }[];
  recurring: { this_move: string; ply: number; similarity: number; game_id: string; san: string; classification: ClassKey; best_san: string }[];
  summary: string;
  moves_analysed: number;
}
interface Popup {
  id: number;
  meta: ClassMeta;
  san: string;
  loss: number;
  best_san: string;
}
interface Badge {
  square: Square;
  color: string;
  symbol: string;
}

/* ------------------------------------------------------------------ constants */
const STORAGE_KEY = "checkora-ai.game-id";

const CLASS_STYLE: Record<ClassKey, { label: string; symbol: string; color: string }> = {
  brilliant: { label: "Brilliant", symbol: "!!", color: "#2dd4bf" },
  great: { label: "Great", symbol: "!", color: "#60a5fa" },
  best: { label: "Best", symbol: "★", color: "#34d399" },
  good: { label: "Good", symbol: "✓", color: "#a3e635" },
  inaccuracy: { label: "Inaccuracy", symbol: "?!", color: "#facc15" },
  mistake: { label: "Mistake", symbol: "?", color: "#fb923c" },
  blunder: { label: "Blunder", symbol: "??", color: "#f43f5e" },
};
const CLASS_ORDER: ClassKey[] = ["brilliant", "great", "best", "good", "inaccuracy", "mistake", "blunder"];

const LEVELS: { key: Difficulty; label: string; hint: string }[] = [
  { key: "easy", label: "Easy", hint: "Skill 1, depth 2" },
  { key: "medium", label: "Medium", hint: "Skill 7, depth 6" },
  { key: "hard", label: "Hard", hint: "Skill 14, depth 10" },
  { key: "expert", label: "Expert", hint: "Skill 20, depth 16" },
];

const QUICK_PROMPTS = ["Why was my last move rated that way?", "Who is winning?", "Give me a plan", "Name this opening"];

const PROMO_GLYPHS: Record<Color, Record<"q" | "r" | "b" | "n", string>> = {
  w: { q: "♕", r: "♖", b: "♗", n: "♘" },
  b: { q: "♛", r: "♜", b: "♝", n: "♞" },
};

const SQUARE_LIGHT = "#c7cfdb";
const SQUARE_DARK = "#5b6b82";

/* ------------------------------------------------------------------ helpers */
function apiBase(): string {
  return process.env.NEXT_PUBLIC_API_URL ?? `http://${window.location.hostname}:8000/api`;
}

async function api<T>(path: string, init?: { method?: "GET" | "POST"; body?: unknown }): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${apiBase()}${path}`, {
      method: init?.method ?? "GET",
      credentials: "include",
      headers: init?.body !== undefined ? { "Content-Type": "application/json" } : undefined,
      body: init?.body !== undefined ? JSON.stringify(init.body) : undefined,
    });
  } catch {
    throw new Error("Can't reach the backend. Start Django on port 8000 and try again.");
  }
  const data = (await res.json().catch(() => ({}))) as { error?: string };
  if (!res.ok) throw new Error(data.error ?? `Request failed (${res.status})`);
  return data as T;
}

function useElementWidth(ref: RefObject<HTMLElement>): number {
  const [width, setWidth] = useState(520);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    setWidth(Math.floor(el.clientWidth) || 520);
    const observer = new ResizeObserver((entries) => {
      const w = Math.floor(entries[0].contentRect.width);
      if (w > 0) setWidth(w);
    });
    observer.observe(el);
    return () => observer.disconnect();
  }, [ref]);
  return width;
}

function squareToXY(square: string, orientation: "white" | "black", size: number) {
  const file = square.charCodeAt(0) - 97;
  const rank = parseInt(square[1], 10) - 1;
  const cell = size / 8;
  const col = orientation === "white" ? file : 7 - file;
  const row = orientation === "white" ? 7 - rank : rank;
  return { x: col * cell, y: row * cell, cell };
}

function formatEval(cp: number, mate: number | null): string {
  if (mate) return `${mate > 0 ? "+" : "-"}M${Math.abs(mate)}`;
  const pawns = cp / 100;
  return `${pawns >= 0 ? "+" : ""}${pawns.toFixed(1)}`;
}

function Rich({ text }: { text: string }) {
  return (
    <>
      {text
        .split("\n")
        .filter((line) => line.trim().length > 0)
        .map((line, i) => (
          <p key={i} className={i > 0 ? "mt-1.5" : ""}>
            {line.split(/(\*\*[^*]+\*\*)/g).map((part, j) =>
              part.startsWith("**") && part.endsWith("**") ? (
                <strong key={j} className="font-semibold text-white">
                  {part.slice(2, -2)}
                </strong>
              ) : (
                <span key={j}>{part}</span>
              ),
            )}
          </p>
        ))}
    </>
  );
}

function ClassDot({ k, size = 18 }: { k: ClassKey; size?: number }) {
  const s = CLASS_STYLE[k];
  return (
    <span
      title={s.label}
      className="inline-flex shrink-0 items-center justify-center rounded-full font-bold leading-none text-ink-950"
      style={{ background: s.color, width: size, height: size, fontSize: Math.round(size * 0.55) }}
    >
      {s.symbol}
    </span>
  );
}

/* ------------------------------------------------------------------ small components */
function EvalBar({ winProb, label, orientation }: { winProb: number; label: string; orientation: "white" | "black" }) {
  const whiteAtBottom = orientation === "white";
  return (
    <div
      className="relative w-4 shrink-0 self-stretch overflow-hidden rounded-lg border border-[color:var(--line)] bg-ink-950 sm:w-5"
      role="img"
      aria-label={`Evaluation ${label}, White has a ${winProb.toFixed(0)} percent chance`}
      title={`Evaluation ${label}`}
    >
      <div
        className={`absolute inset-x-0 bg-slate-100 transition-[height] duration-500 ${whiteAtBottom ? "bottom-0" : "top-0"}`}
        style={{ height: `${Math.max(2, Math.min(98, winProb))}%` }}
      />
      <div className="absolute inset-x-0 top-1/2 h-px bg-amber-500/60" />
    </div>
  );
}

function Sparkline({ series }: { series: { ply: number; win_prob_white: number }[] }) {
  if (series.length < 2) return null;
  const w = 300;
  const h = 84;
  const stepX = w / (series.length - 1);
  const pts = series.map((p, i) => `${(i * stepX).toFixed(1)},${(h - (p.win_prob_white / 100) * h).toFixed(1)}`);
  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="h-24 w-full rounded-xl bg-ink-900" role="img" aria-label="Win probability over the game">
      <defs>
        <linearGradient id="evalFill" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#e2e8f0" stopOpacity="0.5" />
          <stop offset="100%" stopColor="#e2e8f0" stopOpacity="0.05" />
        </linearGradient>
      </defs>
      <line x1="0" x2={w} y1={h / 2} y2={h / 2} stroke="#f59e0b" strokeOpacity="0.4" strokeDasharray="3 4" />
      <polygon points={`0,${h} ${pts.join(" ")} ${w},${h}`} fill="url(#evalFill)" />
      <polyline points={pts.join(" ")} fill="none" stroke="#e2e8f0" strokeWidth="1.8" strokeLinejoin="round" />
    </svg>
  );
}

function AccuracyRing({ value }: { value: number }) {
  const r = 34;
  const c = 2 * Math.PI * r;
  return (
    <svg width="88" height="88" viewBox="0 0 88 88" role="img" aria-label={`Accuracy ${value.toFixed(0)} percent`}>
      <circle cx="44" cy="44" r={r} fill="none" stroke="#232b38" strokeWidth="8" />
      <circle
        cx="44"
        cy="44"
        r={r}
        fill="none"
        stroke="#10b981"
        strokeWidth="8"
        strokeLinecap="round"
        strokeDasharray={`${(value / 100) * c} ${c}`}
        transform="rotate(-90 44 44)"
      />
      <text x="44" y="49" textAnchor="middle" className="fill-slate-100 font-display text-[18px] font-bold">
        {value.toFixed(0)}
      </text>
    </svg>
  );
}

/* ------------------------------------------------------------------ page */
export default function Page() {
  const [game, setGame] = useState<GameView | null>(null);
  const [chat, setChat] = useState<ChatMsg[]>([]);
  const [busy, setBusy] = useState<Busy>(null);
  const [hintBusy, setHintBusy] = useState(false);
  const [chatBusy, setChatBusy] = useState(false);
  const [hint, setHint] = useState<HintPayload | null>(null);
  const [popup, setPopup] = useState<Popup | null>(null);
  const [badge, setBadge] = useState<Badge | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [optimisticFen, setOptimisticFen] = useState<string | null>(null);
  const [selected, setSelected] = useState<Square | null>(null);
  const [pendingPromo, setPendingPromo] = useState<{ from: Square; to: Square } | null>(null);
  const [orientation, setOrientation] = useState<"white" | "black">("white");
  const [setup, setSetup] = useState<{ difficulty: Difficulty; color: SideChoice }>({ difficulty: "medium", color: "white" });
  const [tab, setTab] = useState<Tab>("teacher");
  const [drawer, setDrawer] = useState(false);
  const [review, setReview] = useState<ReviewPayload | null>(null);
  const [reviewLoading, setReviewLoading] = useState(false);
  const [draft, setDraft] = useState("");
  const [aiStalled, setAiStalled] = useState(false);

  const boardRef = useRef<HTMLDivElement>(null);
  const chatEndRef = useRef<HTMLDivElement>(null);
  const movingRef = useRef(false);
  const aiRef = useRef(false);
  const boardWidth = useElementWidth(boardRef);

  /* ---------------------------------------------------------- loading */
  function adoptGame(state: GameView) {
    setGame(state);
    setOrientation(state.player_color === "w" ? "white" : "black");
    setHint(null);
    setPopup(null);
    setBadge(null);
    setSelected(null);
    setPendingPromo(null);
    setOptimisticFen(null);
    setAiStalled(false);
    localStorage.setItem(STORAGE_KEY, state.game_id);
  }

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const saved = localStorage.getItem(STORAGE_KEY);
        const res = await api<{ state: GameView; chat: ChatMsg[] }>(`/state/${saved ? `?game_id=${saved}` : ""}`);
        if (cancelled) return;
        adoptGame(res.state);
        if (res.chat.length > 0) {
          setChat(res.chat);
        } else {
          const history = await api<{ messages: ChatMsg[] }>(`/assistant/chat/?game_id=${res.state.game_id}`);
          if (!cancelled) setChat(history.messages);
        }
      } catch (e) {
        if (!cancelled) setError(e instanceof Error ? e.message : "Could not load the game.");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  /* ---------------------------------------------------------- engine turn */
  useEffect(() => {
    if (!game || game.status !== "active" || game.turn === game.player_color) return;
    if (busy === "move" || busy === "new" || aiRef.current || aiStalled) return;
    aiRef.current = true;
    setBusy("ai");
    const gameId = game.game_id;
    api<{ state: GameView }>("/ai-move/", { method: "POST", body: { game_id: gameId } })
      .then((res) => {
        setGame(res.state);
        setHint(null);
        setBadge(null);
      })
      .catch((e: unknown) => {
        setError(e instanceof Error ? e.message : "The engine could not move.");
        setAiStalled(true);
      })
      .finally(() => {
        aiRef.current = false;
        setBusy(null);
      });
  }, [game, busy, aiStalled]);

  /* ---------------------------------------------------------- review */
  async function loadReview() {
    if (!game) return;
    setReviewLoading(true);
    try {
      setReview(await api<ReviewPayload>(`/review/?game_id=${game.game_id}`));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load the review.");
    } finally {
      setReviewLoading(false);
    }
  }

  const moveCount = game?.moves.length ?? 0;
  const gameStatus = game?.status;
  useEffect(() => {
    if (tab === "review" && game) void loadReview();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tab, moveCount, gameStatus]);

  useEffect(() => {
    if (gameStatus && gameStatus !== "active" && moveCount > 0) setTab("review");
  }, [gameStatus, moveCount]);

  /* ---------------------------------------------------------- transient UI */
  useEffect(() => {
    if (!popup) return;
    const t = setTimeout(() => setPopup(null), 4500);
    return () => clearTimeout(t);
  }, [popup]);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [chat, chatBusy, tab]);

  /* ---------------------------------------------------------- moves */
  const isPlayerTurn = !!game && game.status === "active" && game.turn === game.player_color;
  const canAct = isPlayerTurn && busy === null;

  function submitMove(from: Square, to: Square, promotion?: string): boolean {
    if (!game || movingRef.current || !canAct) return false;
    const chess = new Chess(game.fen);
    let applied;
    try {
      applied = chess.move({ from, to, promotion: promotion ?? "q" });
    } catch {
      return false;
    }
    movingRef.current = true;
    setSelected(null);
    setPendingPromo(null);
    setHint(null);
    setPopup(null);
    setBadge(null);
    setError(null);
    setOptimisticFen(chess.fen());
    setBusy("move");
    api<MoveResult>("/move/", {
      method: "POST",
      body: { game_id: game.game_id, from, to, promotion: applied.promotion },
    })
      .then((res) => {
        setGame(res.state);
        setOptimisticFen(null);
        if (res.chat.length > 0) setChat((c) => [...c, ...res.chat]);
        const meta = res.move.classification;
        setPopup({ id: Date.now(), meta, san: res.move.san, loss: res.move.loss, best_san: res.move.best_san });
        setBadge({ square: res.move.to, color: meta.color, symbol: meta.symbol });
      })
      .catch((e: unknown) => {
        setOptimisticFen(null);
        setError(e instanceof Error ? e.message : "That move could not be played.");
      })
      .finally(() => {
        movingRef.current = false;
        setBusy(null);
      });
    return true;
  }

  /** Entry point for drag-and-drop and click-to-move; routes promotions to our own picker. */
  function requestMove(from: Square, to: Square): boolean {
    if (!game || !canAct) return false;
    const options = new Chess(game.fen).moves({ square: from, verbose: true }).filter((m) => m.to === to);
    if (options.length === 0) return false;
    if (options.some((m) => m.promotion)) {
      setSelected(null);
      setPendingPromo({ from, to });
      return false; // snap the pawn back; the picker finishes the move
    }
    return submitMove(from, to);
  }

  function onSquareClick(square: Square) {
    if (!game || !canAct) return;
    const chess = new Chess(game.fen);
    if (selected) {
      const reachable = chess.moves({ square: selected, verbose: true }).some((m) => m.to === square);
      if (reachable) {
        requestMove(selected, square);
        return;
      }
    }
    const piece = chess.get(square);
    if (piece && piece.color === game.player_color) {
      setSelected(square === selected ? null : square);
    } else {
      setSelected(null);
    }
  }

  /* ---------------------------------------------------------- assistant */
  async function askForHint() {
    if (!game || !canAct || hintBusy) return;
    setHintBusy(true);
    setError(null);
    try {
      const res = await api<HintPayload>("/assistant/hint/", { method: "POST", body: { game_id: game.game_id } });
      setHint(res);
      if (res.chat) setChat((c) => [...c, ...res.chat!]);
      setTab("teacher");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not get a hint.");
    } finally {
      setHintBusy(false);
    }
  }

  async function sendChat(text: string) {
    const message = text.trim();
    if (!message || !game || chatBusy) return;
    const tempId = -Date.now();
    setDraft("");
    setChat((c) => [...c, { id: tempId, role: "user", kind: "chat", content: message, created_at: "" }]);
    setChatBusy(true);
    try {
      const res = await api<{ messages: ChatMsg[]; hint: HintPayload | null }>("/assistant/chat/", {
        method: "POST",
        body: { game_id: game.game_id, message },
      });
      setChat((c) => [...c.filter((m) => m.id !== tempId), ...res.messages]);
      if (res.hint) setHint(res.hint);
    } catch (e) {
      setChat((c) => c.filter((m) => m.id !== tempId));
      setDraft(message);
      setError(e instanceof Error ? e.message : "The teacher could not reply.");
    } finally {
      setChatBusy(false);
    }
  }

  /* ---------------------------------------------------------- game controls */
  async function startNewGame() {
    if (busy === "move" || busy === "new") return;
    setBusy("new");
    setError(null);
    try {
      const res = await api<{ state: GameView; chat: ChatMsg[] }>("/new-game/", { method: "POST", body: setup });
      aiRef.current = false;
      adoptGame(res.state);
      setChat(res.chat);
      setReview(null);
      setTab("teacher");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not start a new game.");
    } finally {
      setBusy(null);
    }
  }

  async function resign() {
    if (!game || game.status !== "active" || busy === "move") return;
    if (!window.confirm("Resign this game?")) return;
    try {
      const res = await api<{ state: GameView }>("/resign/", { method: "POST", body: { game_id: game.game_id } });
      setGame(res.state);
      setHint(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not resign.");
    }
  }

  /* ---------------------------------------------------------- derived board data */
  const fen = optimisticFen ?? game?.fen ?? "start";

  const squareStyles = useMemo(() => {
    const styles: Record<string, Record<string, string | number>> = {};
    if (!game) return styles;
    if (game.last_move && !optimisticFen) {
      styles[game.last_move.from] = { background: "rgba(148, 163, 184, 0.35)" };
      styles[game.last_move.to] = { background: "rgba(148, 163, 184, 0.5)" };
    }
    const chess = new Chess(game.fen);
    if (game.in_check && !optimisticFen) {
      for (const row of chess.board()) {
        for (const p of row) {
          if (p && p.type === "k" && p.color === chess.turn()) {
            styles[p.square] = { background: "radial-gradient(circle, rgba(244,63,94,0.9) 0%, rgba(244,63,94,0) 72%)" };
          }
        }
      }
    }
    if (selected && !optimisticFen) {
      styles[selected] = { background: "rgba(250, 204, 21, 0.45)" };
      for (const m of chess.moves({ square: selected, verbose: true })) {
        styles[m.to] = m.captured
          ? { background: "radial-gradient(circle, transparent 58%, rgba(15,23,42,0.5) 60%, rgba(15,23,42,0.5) 72%, transparent 74%)" }
          : { background: "radial-gradient(circle, rgba(15,23,42,0.5) 20%, transparent 22%)" };
      }
    }
    if (hint) {
      // source piece: golden / amber; destination: emerald green
      styles[hint.from] = {
        background: "rgba(245, 158, 11, 0.62)",
        boxShadow: "inset 0 0 0 4px #f59e0b, 0 0 22px 3px rgba(245, 158, 11, 0.8)",
      };
      styles[hint.to] = {
        background: "rgba(16, 185, 129, 0.58)",
        boxShadow: "inset 0 0 0 4px #10b981, 0 0 18px 2px rgba(16, 185, 129, 0.65)",
      };
    }
    return styles;
  }, [game, selected, hint, optimisticFen]);

  const arrows = useMemo(
    () => (hint ? ([[hint.from, hint.to, "rgba(16, 185, 129, 0.95)"]] as [Square, Square, string][]) : []),
    [hint],
  );

  const evalLabel = game ? formatEval(game.evaluation.cp, game.evaluation.mate) : "0.0";
  const winProb = game?.evaluation.win_prob_white ?? 50;
  const promoColor = game?.player_color ?? "w";
  const badgeXY = badge ? squareToXY(badge.square, orientation, boardWidth) : null;
  const thinking = busy === "ai";

  /* ---------------------------------------------------------- render */
  return (
    <div className="mx-auto flex min-h-screen max-w-[1320px] flex-col gap-4 px-3 py-4 sm:px-5 lg:px-6">
      <header className="flex items-center justify-between gap-3">
        <div>
//           <h1 className="font-display text-2xl font-bold tracking-tight text-slate-50 sm:text-3xl">Checkora AI</h1>
          <h1 className="font-display text-2xl font-bold tracking-tight text-slate-50 sm:text-3xl">Chess Teacher AI</h1>
          <p className="text-sm text-slate-400">Play Stockfish. Learn from every move.</p>
        </div>
        <button className="btn-ghost lg:hidden" onClick={() => setDrawer(true)} aria-label="Open the chess teacher">
          Teacher
          {chat.length > 0 && <span className="rounded-full bg-amber-500 px-1.5 text-xs font-bold text-ink-950">{chat.length}</span>}
        </button>
      </header>

      {error && (
        <div role="alert" className="flex items-start justify-between gap-3 rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-100">
          <span>{error}</span>
          <span className="flex shrink-0 gap-2">
            {aiStalled && (
              <button
                className="font-semibold underline underline-offset-2"
                onClick={() => {
                  setError(null);
                  setAiStalled(false);
                }}
              >
                Retry engine
              </button>
            )}
            <button className="font-semibold underline underline-offset-2" onClick={() => setError(null)}>
              Dismiss
            </button>
          </span>
        </div>
      )}

      <main className="grid flex-1 items-start gap-5 lg:grid-cols-[minmax(0,1fr)_400px]">
        {/* ------------------------------------------------ board column */}
        <section className="flex min-w-0 flex-col gap-3">
          <div className="panel flex flex-wrap items-center gap-x-4 gap-y-3 p-3">
            <div className="seg" role="group" aria-label="Difficulty for the next game">
              {LEVELS.map((l) => (
                <button key={l.key} title={l.hint} aria-pressed={setup.difficulty === l.key} onClick={() => setSetup((s) => ({ ...s, difficulty: l.key }))}>
                  {l.label}
                </button>
              ))}
            </div>
            <div className="seg" role="group" aria-label="Your side for the next game">
              {(["white", "black", "random"] as SideChoice[]).map((c) => (
                <button key={c} aria-pressed={setup.color === c} onClick={() => setSetup((s) => ({ ...s, color: c }))}>
                  {c[0].toUpperCase() + c.slice(1)}
                </button>
              ))}
            </div>
            <div className="ml-auto flex gap-2">
              <button className="btn-ghost" onClick={() => setOrientation((o) => (o === "white" ? "black" : "white"))}>
                Flip board
              </button>
              <button className="btn-ghost" onClick={resign} disabled={!game || game.status !== "active" || busy === "move"}>
                Resign
              </button>
              <button className="btn-primary" onClick={startNewGame} disabled={busy === "move" || busy === "new"}>
                {busy === "new" ? "Starting..." : "New game"}
              </button>
            </div>
          </div>

          <div className="mx-auto flex w-full items-stretch gap-3" style={{ maxWidth: "max(340px, min(100%, 720px, calc(100dvh - 330px)))" }}>
            <EvalBar winProb={winProb} label={evalLabel} orientation={orientation} />
            <div className="board-shell min-w-0 flex-1">
              <div ref={boardRef} className="relative w-full">
                <Chessboard
                  id="checkora-board"
                  position={fen}
                  boardWidth={boardWidth}
                  boardOrientation={orientation}
                  onPieceDrop={(from: Square, to: Square) => requestMove(from, to)}
                  onPieceDragBegin={(_piece: string, square: Square) => {
                    if (canAct) setSelected(square);
                  }}
                  onSquareClick={onSquareClick}
                  onPromotionCheck={() => false}
                  isDraggablePiece={({ piece }: { piece: string }) => canAct && piece[0] === game?.player_color}
                  customSquareStyles={squareStyles}
                  customArrows={arrows}
                  customArrowColor="rgba(16, 185, 129, 0.95)"
                  customDarkSquareStyle={{ backgroundColor: SQUARE_DARK }}
                  customLightSquareStyle={{ backgroundColor: SQUARE_LIGHT }}
                  customBoardStyle={{ borderRadius: "6px", overflow: "hidden" }}
                  animationDuration={180}
                />

                {badge && badgeXY && (
                  <span
                    className="pointer-events-none absolute z-10 flex items-center justify-center rounded-full border-2 border-ink-950 font-bold leading-none text-ink-950 shadow-lg"
                    style={{
                      left: badgeXY.x + badgeXY.cell - badgeXY.cell * 0.34,
                      top: Math.max(0, badgeXY.y - badgeXY.cell * 0.12),
                      width: badgeXY.cell * 0.42,
                      height: badgeXY.cell * 0.42,
                      fontSize: badgeXY.cell * 0.2,
                      background: badge.color,
                    }}
                  >
                    {badge.symbol}
                  </span>
                )}

                {popup && (
                  <div
                    key={popup.id}
                    role="status"
                    className="pointer-events-none absolute left-1/2 top-3 z-20 flex w-[min(92%,330px)] animate-pop items-center gap-3 rounded-xl border border-white/10 bg-ink-950/95 px-3.5 py-2.5 shadow-2xl backdrop-blur"
                  >
                    <ClassDot k={popup.meta.key} size={34} />
                    <div className="min-w-0 text-sm">
                      <p className="font-display text-base font-semibold text-white">
                        {popup.san} is {popup.meta.label.toLowerCase()}
                      </p>
                      <p className="text-slate-300">
                        {popup.loss >= 5 && popup.best_san ? `Better was ${popup.best_san} (-${popup.loss.toFixed(0)}% win chance).` : popup.meta.description}
                      </p>
                    </div>
                  </div>
                )}

                {pendingPromo && (
                  <div className="absolute inset-0 z-30 flex items-center justify-center rounded-md bg-ink-950/75 backdrop-blur-sm">
                    <div className="panel flex flex-col items-center gap-3 p-4">
                      <p className="font-display text-base font-semibold">Promote your pawn to</p>
                      <div className="flex gap-2">
                        {(["q", "r", "b", "n"] as const).map((p) => (
                          <button
                            key={p}
                            className="btn-ghost h-14 w-14 !p-1"
                            aria-label={{ q: "Queen", r: "Rook", b: "Bishop", n: "Knight" }[p]}
                            onClick={() => submitMove(pendingPromo.from, pendingPromo.to, p)}
                          >
                            <span className="text-4xl leading-none text-slate-100" aria-hidden>
                              {PROMO_GLYPHS[promoColor][p]}
                            </span>
                          </button>
                        ))}
                      </div>
                      <button className="text-sm text-slate-400 underline underline-offset-2" onClick={() => setPendingPromo(null)}>
                        Cancel
                      </button>
                    </div>
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* ------------------------------------------------ status tracker + assistance */}
          <div className="mx-auto flex w-full flex-col gap-3" style={{ maxWidth: "max(340px, min(100%, 720px, calc(100dvh - 330px)))" }}>
            <div className="panel flex flex-wrap items-center justify-between gap-2 px-4 py-3" aria-live="polite">
              <div className="flex items-center gap-2.5">
                <span
                  className={`h-2.5 w-2.5 rounded-full ${
                    game?.status !== "active" ? "bg-slate-500" : isPlayerTurn ? "bg-emerald-400" : "bg-amber-400"
                  }`}
                />
                <p className="font-display text-base font-semibold text-slate-50">
                  {game ? game.status_text : "Loading game..."}
                </p>
                {thinking && (
                  <span className="typing" aria-hidden>
                    <span />
                    <span />
                    <span />
                  </span>
                )}
              </div>
              <div className="flex flex-wrap gap-1.5">
                <span className="chip">{game?.difficulty_label ?? "..."}</span>
                <span className="chip">Eval {evalLabel}</span>
                <span className="chip">{moveCount} moves</span>
                {game && game.result && <span className="chip">Result {game.result}</span>}
              </div>
            </div>

            <button
              className={`btn-assist ${hintBusy ? "assist-busy" : ""}`}
              onClick={askForHint}
              disabled={!canAct || hintBusy}
              aria-label="Need assistance: show the best move"
            >
              {hintBusy ? "Stockfish is looking for the best move..." : "Need Assistance"}
            </button>

            {hint && (
              <div className="panel flex animate-slidein items-start justify-between gap-3 border-amber-500/30 px-4 py-3 text-sm">
                <div className="flex flex-col gap-1.5">
                  <p className="font-semibold text-slate-100">
                    Suggested: {hint.san} ({hint.piece})
                  </p>
                  <p className="flex flex-wrap items-center gap-x-4 gap-y-1 text-slate-300">
                    <span className="inline-flex items-center gap-1.5">
                      <span className="h-3 w-3 rounded-sm bg-amber-500" /> Piece to move ({hint.from})
                    </span>
                    <span className="inline-flex items-center gap-1.5">
                      <span className="h-3 w-3 rounded-sm bg-emerald-500" /> Destination ({hint.to})
                    </span>
                  </p>
                </div>
                <button className="text-slate-400 hover:text-white" onClick={() => setHint(null)} aria-label="Clear the hint">
                  Clear
                </button>
              </div>
            )}
          </div>
        </section>

        {/* ------------------------------------------------ teacher drawer / side panel */}
        {drawer && <div className="fixed inset-0 z-30 bg-black/60 lg:hidden" onClick={() => setDrawer(false)} aria-hidden />}
        <aside
          className={`panel fixed inset-y-0 right-0 z-40 flex w-[min(420px,100vw)] flex-col overflow-hidden rounded-none transition-transform duration-200 lg:sticky lg:top-4 lg:z-auto lg:h-[calc(100dvh-2rem)] lg:w-auto lg:translate-x-0 lg:rounded-2xl ${
            drawer ? "translate-x-0" : "translate-x-full"
          }`}
          aria-label="Chess teacher"
        >
          <div className="flex items-center justify-between gap-2 border-b border-[color:var(--line)] p-2.5">
            <div className="seg" role="tablist">
              {(
                [
                  ["teacher", "Teacher"],
                  ["moves", "Moves"],
                  ["review", "Review"],
                ] as [Tab, string][]
              ).map(([key, label]) => (
                <button key={key} role="tab" aria-selected={tab === key} aria-pressed={tab === key} onClick={() => setTab(key)}>
                  {label}
                </button>
              ))}
            </div>
            <button className="btn-ghost lg:hidden" onClick={() => setDrawer(false)}>
              Close
            </button>
          </div>

          {tab === "teacher" && (
            <>
              <div className="flex-1 space-y-3 overflow-y-auto p-4">
                {chat.length === 0 && <p className="text-sm text-slate-400">Your teacher will comment on the game here.</p>}
                {chat.map((m) => (
                  <div key={m.id} className={`flex animate-slidein ${m.role === "user" ? "justify-end" : "justify-start"}`}>
                    <div
                      className={`max-w-[88%] rounded-2xl px-3.5 py-2.5 text-sm leading-relaxed ${
                        m.role === "user"
                          ? "rounded-br-md bg-slate-100 text-ink-950"
                          : `rounded-bl-md border bg-ink-800 text-slate-200 ${
                              m.kind === "hint" ? "border-amber-500/40" : "border-[color:var(--line)]"
                            }`
                      }`}
                    >
                      {m.role === "user" ? m.content : <Rich text={m.content} />}
                    </div>
                  </div>
                ))}
                {chatBusy && (
                  <div className="flex justify-start">
                    <div className="typing rounded-2xl rounded-bl-md border border-[color:var(--line)] bg-ink-800 px-3.5 py-3" aria-label="Teacher is typing">
                      <span />
                      <span />
                      <span />
                    </div>
                  </div>
                )}
                <div ref={chatEndRef} />
              </div>
              <div className="border-t border-[color:var(--line)] p-3">
                <div className="mb-2 flex flex-wrap gap-1.5">
                  {QUICK_PROMPTS.map((q) => (
                    <button key={q} className="chip hover:bg-ink-700" onClick={() => sendChat(q)} disabled={chatBusy || !game}>
                      {q}
                    </button>
                  ))}
                </div>
                <form
                  className="flex gap-2"
                  onSubmit={(e) => {
                    e.preventDefault();
                    void sendChat(draft);
                  }}
                >
                  <input
                    value={draft}
                    onChange={(e) => setDraft(e.target.value)}
                    placeholder="Ask your teacher anything about this game"
                    maxLength={1000}
                    className="min-w-0 flex-1 rounded-xl border border-[color:var(--line)] bg-ink-900 px-3.5 py-2.5 text-sm text-slate-100 placeholder:text-slate-500 focus:border-amber-500/70 focus:outline-none focus:ring-2 focus:ring-amber-500/30"
                    aria-label="Message to your chess teacher"
                  />
                  <button type="submit" className="btn-primary" disabled={chatBusy || draft.trim().length === 0}>
                    Send
                  </button>
                </form>
              </div>
            </>
          )}

          {tab === "moves" && (
            <div className="flex-1 overflow-y-auto p-3">
              {!game || game.moves.length === 0 ? (
                <p className="p-2 text-sm text-slate-400">No moves yet. Make your first move on the board.</p>
              ) : (
                <ol className="grid grid-cols-[2.2rem_1fr_1fr] gap-x-2 gap-y-1 text-sm">
                  {Array.from({ length: Math.ceil(game.moves.length / 2) }, (_, i) => {
                    const white = game.moves[i * 2];
                    const black = game.moves[i * 2 + 1];
                    const cell = (m?: MoveRecord) =>
                      m ? (
                        <span className="flex items-center gap-1.5 rounded-lg bg-ink-800 px-2 py-1.5" title={m.best_san && m.classification && m.san !== m.best_san ? `Best was ${m.best_san}` : undefined}>
                          <span className="font-semibold text-slate-100">{m.san}</span>
                          {m.classification && <ClassDot k={m.classification} size={16} />}
                        </span>
                      ) : (
                        <span />
                      );
                    return (
                      <li key={i} className="contents">
                        <span className="py-1.5 text-right text-slate-500">{i + 1}.</span>
                        {cell(white)}
                        {cell(black)}
                      </li>
                    );
                  })}
                </ol>
              )}
              {game && game.pgn && (
                <div className="mt-4 rounded-xl bg-ink-900 p-3">
                  <div className="mb-1.5 flex items-center justify-between">
                    <p className="text-xs text-slate-400">PGN</p>
                    <button className="text-xs text-slate-300 underline underline-offset-2" onClick={() => navigator.clipboard?.writeText(game.pgn)}>
                      Copy
                    </button>
                  </div>
                  <p className="break-words text-xs leading-relaxed text-slate-300">{game.pgn}</p>
                </div>
              )}
            </div>
          )}

          {tab === "review" && (
            <div className="flex-1 space-y-4 overflow-y-auto p-4">
              {!review || review.moves_analysed === 0 ? (
                <p className="text-sm text-slate-400">
                  {reviewLoading ? "Analysing your game..." : "Play a few moves and your review will appear here."}
                </p>
              ) : (
                <>
                  <div className="flex items-center gap-4">
                    <AccuracyRing value={review.accuracy} />
                    <div>
                      <p className="font-display text-lg font-semibold text-slate-50">Your accuracy</p>
                      <p className="text-sm text-slate-300">{review.summary}</p>
                    </div>
                  </div>

                  <div className="grid grid-cols-2 gap-2">
                    {CLASS_ORDER.map((k) => (
                      <div key={k} className="flex items-center justify-between rounded-lg bg-ink-800 px-3 py-2 text-sm">
                        <span className="flex items-center gap-2">
                          <ClassDot k={k} size={18} />
                          {CLASS_STYLE[k].label}
                        </span>
                        <span className="font-semibold text-slate-100">{review.counts[k]}</span>
                      </div>
                    ))}
                  </div>

                  <div>
                    <p className="mb-1.5 text-sm font-semibold text-slate-200">Advantage over time</p>
                    <Sparkline series={review.series} />
                    <p className="mt-1 text-xs text-slate-500">Higher means better for White. The dashed line is equal.</p>
                  </div>

                  {review.key_moments.length > 0 && (
                    <div>
                      <p className="mb-1.5 text-sm font-semibold text-slate-200">Key moments</p>
                      <ul className="space-y-1.5">
                        {review.key_moments.map((k) => (
                          <li key={k.ply} className="flex items-start gap-2.5 rounded-lg bg-ink-800 px-3 py-2 text-sm">
                            <ClassDot k={k.classification} size={20} />
                            <span className="text-slate-300">
                              Move {k.move_number}: <strong className="text-white">{k.san}</strong> lost about {k.loss.toFixed(0)}% win chance
                              {k.best_san ? (
                                <>
                                  . Better was <strong className="text-white">{k.best_san}</strong>.
                                </>
                              ) : (
                                "."
                              )}
                            </span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {review.recurring.length > 0 && (
                    <div>
                      <p className="mb-1.5 text-sm font-semibold text-slate-200">Patterns from earlier games</p>
                      <ul className="space-y-1.5">
                        {review.recurring.map((r) => (
                          <li key={`${r.ply}-${r.game_id}`} className="rounded-lg border border-amber-500/30 bg-amber-500/5 px-3 py-2 text-sm text-slate-300">
                            Your <strong className="text-white">{r.this_move}</strong> resembles an earlier {r.classification} (<strong className="text-white">{r.san}</strong>,{" "}
                            {(r.similarity * 100).toFixed(0)}% similar).
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  <button className="btn-ghost w-full" onClick={() => void loadReview()} disabled={reviewLoading}>
                    {reviewLoading ? "Refreshing..." : "Refresh review"}
                  </button>
                </>
              )}
            </div>
          )}
        </aside>
      </main>
    </div>
  );
}
