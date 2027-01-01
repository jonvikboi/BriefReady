import {
  useEffect,
  useRef,
  useState,
  type ReactNode,
  type PointerEvent,
} from "react";
import {
  animate,
  motion,
  useMotionValue,
  useReducedMotion,
  useTransform,
} from "motion/react";
import {
  ArrowLeft,
  ArrowRight,
  Check,
  Clock,
  MessageCircle,
  GripHorizontal,
  X,
} from "lucide-react";

type Choice = "Include" | "Exclude" | "Deferred" | "Discuss";
type Props = {
  binary: boolean;
  busy: boolean;
  remaining: number;
  group: string;
  number: number;
  decide: (value: Choice) => Promise<boolean>;
  children: ReactNode;
};

export function SwipeCard({
  binary,
  busy,
  remaining,
  group,
  number,
  decide,
  children,
}: Props) {
  const reduced = useReducedMotion();
  const x = useMotionValue(0),
    y = useMotionValue(0);
  const tilt = useTransform(x, [-200, 0, 200], [-12, 0, 12]);
  const opacity = useMotionValue(1);
  const ref = useRef<HTMLElement>(null);
  const pending = useRef(false);
  const drag = useRef<{
    id: number;
    left: number;
    top: number;
    time: number;
    vertical: boolean;
    width: number;
  } | null>(null);
  const [cue, setCue] = useState<Choice>();
  const [dragDir, setDragDir] = useState<"Include" | "Exclude">();
  const prevCue = useRef<Choice | undefined>(undefined);
  const threshold = (width: number) => Math.max(46, width * 0.28);
  function haptic(ms: number) {
    if (reduced || typeof navigator === "undefined" || !("vibrate" in navigator))
      return;
    try {
      navigator.vibrate(ms);
    } catch {
      /* ignore unsupported devices */
    }
  }
  function reset() {
    drag.current = null;
    prevCue.current = undefined;
    setCue(undefined);
    setDragDir(undefined);
    for (const axis of [x, y])
      animate(axis, 0, { duration: reduced ? 0 : 0.18, ease: "easeOut" });
    animate(opacity, 1, { duration: reduced ? 0 : 0.14 });
  }
  async function commit(value: Choice) {
    if (busy || pending.current) return;
    pending.current = true;
    haptic(16);
    setCue(value);
    setDragDir(undefined);
    const horizontal = value === "Include" || value === "Exclude";
    const direction = value === "Include" || value === "Deferred" ? 1 : -1;
    const duration = reduced ? 0 : 0.18;
    if (!reduced)
      animate(
        horizontal ? x : y,
        direction * (horizontal ? ref.current?.offsetWidth || 320 : 160),
        { duration, ease: "easeIn" },
      );
    const exit = reduced ? undefined : animate(opacity, 0.15, { duration });
    try {
      // Let the gesture finish before replacing the question. Never advance without an acknowledgement.
      if (exit) await exit;
      if (!(await decide(value))) reset();
    } finally {
      pending.current = false;
    }
  }
  function start(e: PointerEvent<HTMLElement>) {
    const target = e.target as Element;
    const vertical = !!target.closest(".handle");
    if (
      !e.isPrimary ||
      e.button !== 0 ||
      busy ||
      pending.current ||
      (!binary && !vertical) ||
      target.closest("button,input,textarea,label,select,a")
    )
      return;
    e.currentTarget.setPointerCapture(e.pointerId);
    x.stop();
    y.stop();
    drag.current = {
      id: e.pointerId,
      left: e.clientX,
      top: e.clientY,
      time: e.timeStamp,
      vertical,
      width: e.currentTarget.offsetWidth,
    };
  }
  function move(e: PointerEvent<HTMLElement>, release = false) {
    const d = drag.current;
    if (!d || d.id !== e.pointerId) return;
    const dx = e.clientX - d.left,
      dy = e.clientY - d.top;
    const delta = d.vertical ? dy : dx;
    const distance = Math.abs(delta);
    const clearDirection = distance > Math.abs(d.vertical ? dx : dy);
    const fast =
      distance > 42 && distance / Math.max(1, e.timeStamp - d.time) > 0.65;
    const ready =
      clearDirection &&
      (distance >= (d.vertical ? 68 : threshold(d.width)) || (release && fast));
    const choice = d.vertical
      ? delta > 0
        ? "Deferred"
        : "Discuss"
      : delta > 0
        ? "Include"
        : "Exclude";
    if (release) {
      drag.current = null;
      if (ready && !busy) void commit(choice);
      else reset();
    } else {
      if (!reduced)
        (d.vertical ? y : x).set(
          clearDirection ? delta * (d.vertical ? 0.72 : 0.9) : 0,
        );
      const nextCue = ready ? choice : undefined;
      if (nextCue && nextCue !== prevCue.current) haptic(10);
      prevCue.current = nextCue;
      setCue(nextCue);
      if (!d.vertical && clearDirection && distance > 22) {
        setDragDir(delta > 0 ? "Include" : "Exclude");
      } else {
        setDragDir(undefined);
      }
    }
  }
  useEffect(() => {
    const node = ref.current;
    if (node && document.activeElement === document.body)
      node.focus({ preventScroll: true });
  }, []);
  useEffect(() => {
    if (!binary) return;
    const onKey = (e: KeyboardEvent) => {
      const target = e.target as Element | null;
      if (
        e.defaultPrevented ||
        e.altKey ||
        e.ctrlKey ||
        e.metaKey ||
        e.repeat ||
        busy ||
        pending.current ||
        drag.current ||
        target === ref.current ||
        target?.closest("input,textarea,select,button,a,[role='dialog'],[contenteditable='true']")
      )
        return;
      if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
        e.preventDefault();
        void commit(e.key === "ArrowRight" ? "Include" : "Exclude");
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });
  return (
    <div className="swipeDeck" data-depth={Math.min(2, remaining)}>
      <motion.section
        className="paper card swipeCard"
        ref={ref}
        tabIndex={0}
        aria-label="Decision card"
        aria-keyshortcuts={binary ? "ArrowLeft ArrowRight" : undefined}
        data-binary={binary}
        data-cue={cue}
        data-drag-dir={dragDir}
        style={{ x, y, rotate: tilt, opacity }}
        initial={reduced ? false : { scale: 0.965 }}
        animate={{ scale: 1 }}
        transition={{ duration: 0.2 }}
        onPointerDown={start}
        onPointerMove={(e) => move(e)}
        onPointerUp={(e) => move(e, true)}
        onLostPointerCapture={() => {
          if (drag.current) reset();
        }}
        onPointerCancel={() => {
          if (drag.current) reset();
        }}
        onKeyDown={(e) => {
          if (e.key === "Escape" && drag.current) reset();
          if (
            e.target !== e.currentTarget ||
            !binary ||
            e.altKey ||
            e.ctrlKey ||
            e.metaKey ||
            e.repeat ||
            drag.current
          )
            return;
          if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
            e.preventDefault();
            void commit(e.key === "ArrowRight" ? "Include" : "Exclude");
          }
        }}
      >
        <div className="deckBanner" data-scene={number % 3}>
          <span>{group}</span>
          <div
            className="handle"
            title="Drag up to discuss or down to decide later"
          >
            <GripHorizontal aria-hidden />
          </div>
          <span>{String(number).padStart(2, "0")}</span>
        </div>
        {cue && (
          <div aria-hidden className="swipeStamp">
            {cue === "Include" ? <Check /> : cue === "Exclude" ? <X /> : null}
            {cue === "Deferred" ? "Later" : cue}
          </div>
        )}
        {children}
        <fieldset disabled={busy}>
          {binary ? (
            <div className="grid2 swipeChoices">
              <button className="border" onClick={() => commit("Exclude")}>
                <X />
                Exclude
              </button>
              <button className="border" onClick={() => commit("Include")}>
                <Check />
                Include
              </button>
            </div>
          ) : null}
          <div className="grid2">
            <button onClick={() => commit("Discuss")}>
              <MessageCircle />
              Discuss
            </button>
            <button onClick={() => commit("Deferred")}>
              <Clock />
              Decide later
            </button>
          </div>
        </fieldset>

        {binary && (
          <div className="swipeGuide">
            <ArrowLeft aria-hidden /> Swipe, drag or use arrow keys{" "}
            <ArrowRight aria-hidden />
          </div>
        )}
      </motion.section>
    </div>
  );
}
