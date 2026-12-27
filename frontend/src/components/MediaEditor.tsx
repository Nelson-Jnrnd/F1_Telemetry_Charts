import { useEffect, useRef, useState } from "react";
import { ExternalLink, Search, Trash2, Upload } from "lucide-react";
import * as api from "../api";
import { fileSize, seconds } from "../lib/exploration.mjs";
import type { MediaPost, MediaSearch, MediaUpload, PreparedMedia, ReportMedia, ReportMediaSource, ReportView, VideoCut } from "../types";
import { Button } from "./ui/Button";
import { Choice } from "./ui/Choice";
import { Field } from "./ui/Field";

type MediaEditorProps = {
  reportId: string;
  view: ReportView | null;
  media: ReportMedia | null;
  /** `open` is true while a file still needs a cut or a source. */
  onChange: (media: ReportMedia | null, open: boolean) => void;
};

const linkClass =
  "inline-flex min-h-9 items-center gap-1.5 rounded-md text-sm font-medium text-ink underline underline-offset-2 focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent";

/** One image or video for a takeaway: a file of the analyst, or one found on a network. */
export function MediaEditor({ reportId, view, media, onChange }: MediaEditorProps) {
  const [upload, setUpload] = useState<MediaUpload | null>(null);
  const [ready, setReady] = useState<PreparedMedia | null>(
    media && { file: media.file, added_bytes: 0, start: media.start, end: media.end, message: null }
  );
  const [source, setSource] = useState<ReportMediaSource | null>(media?.source ?? null);
  const [original, setOriginal] = useState<string | null>(null);
  const [post, setPost] = useState<MediaPost | null>(null);
  const [searching, setSearching] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const picker = useRef<HTMLInputElement>(null);
  const alive = useRef(true);

  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);
  useEffect(() => () => void (original && URL.revokeObjectURL(original)), [original]);

  const named = source !== null && (source.own || source.author.trim() !== "");
  const active = busy !== null || upload !== null || ready !== null;

  function report(nextReady: PreparedMedia | null, nextSource: ReportMediaSource | null, open: boolean) {
    const complete = nextReady && nextSource && (nextSource.own || nextSource.author.trim());
    onChange(
      complete ? { file: nextReady.file, source: { ...nextSource, link: nextSource.link?.trim() || null }, start: nextReady.start, end: nextReady.end } : null,
      open && !complete
    );
  }

  function changeSource(next: ReportMediaSource) {
    setSource(next);
    report(ready, next, active);
  }

  async function run<T>(label: string, work: () => Promise<T>): Promise<T | null> {
    setBusy(label);
    setError(null);
    try {
      const result = await work();
      return alive.current ? result : null;
    } catch (reason) {
      if (alive.current) setError(reason instanceof Error ? reason.message : String(reason));
      return null;
    } finally {
      if (alive.current) setBusy(null);
    }
  }

  async function add(file: File) {
    const earlier = { upload, ready };
    setUpload(null);
    setReady(null);
    report(null, source, true);
    const received = await run("Reading the file…", () => api.uploadMedia(reportId, file));
    if (!alive.current) return;
    if (!received) {
      setUpload(earlier.upload);
      setReady(earlier.ready);
      report(earlier.ready, source, earlier.upload !== null || earlier.ready !== null);
      return;
    }
    setUpload(received);
    setOriginal(received.kind === "video" ? URL.createObjectURL(file) : null);
    setReady(received.ready);
    setSearching(false);
    report(received.ready, source, true);
  }

  async function cut(wanted: VideoCut) {
    if (!upload) return;
    const made = await run("Cutting the video…", () => api.cutMedia(reportId, upload.upload_id, wanted));
    if (!made) return;
    setReady(made);
    report(made, source, true);
  }

  function remove() {
    // Files that are already in the report stay there until the takeaway is saved.
    for (const name of [upload?.upload_id, upload && ready?.file]) if (name) api.discardMedia(reportId, name).catch(() => undefined);
    setUpload(null);
    setReady(null);
    setOriginal(null);
    setPost(null);
    setSource(null);
    setError(null);
    onChange(null, false);
  }

  function choose(found: MediaPost) {
    setPost(found);
    setSearching(false);
    changeSource({ own: false, author: `${found.author}, ${found.network}`.slice(0, 200), link: found.link });
  }

  return (
    <fieldset className="grid min-w-0 gap-3 rounded-md border border-line p-3">
      <legend className="px-1 text-sm font-medium text-ink">Image or video (optional)</legend>
      <input
        ref={picker}
        type="file"
        className="sr-only"
        tabIndex={-1}
        aria-label="Image or video file"
        accept="image/jpeg,image/png,image/webp,video/mp4,video/quicktime,video/webm"
        onChange={(event) => {
          const file = event.target.files?.[0];
          event.target.value = "";
          if (file) add(file);
        }}
      />
      <div className="flex flex-wrap gap-2">
        <Button className="min-h-10" icon={<Upload className="h-4 w-4" />} disabled={busy !== null} onClick={() => picker.current?.click()}>
          {active ? "Replace file" : "My file"}
        </Button>
        <Button className="min-h-10" icon={<Search className="h-4 w-4" />} aria-expanded={searching} onClick={() => setSearching(!searching)}>
          Search networks
        </Button>
        {(active || post) && (
          <Button variant="ghost" className="min-h-10" icon={<Trash2 className="h-4 w-4" />} disabled={busy !== null} onClick={remove}>
            Remove
          </Button>
        )}
      </div>

      {searching && <NetworkSearch reportId={reportId} onChoose={choose} />}

      {post && !active && (
        <p className="text-sm text-ink">
          Save the file from{" "}
          <a className="underline underline-offset-2" href={post.link} target="_blank" rel="noopener noreferrer">
            the post
          </a>
          , then add it with My file.
        </p>
      )}

      {busy && (
        <p className="text-sm text-muted" role="status">
          {busy}
        </p>
      )}
      {error && (
        <p className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800" role="alert">
          {error}
        </p>
      )}

      {upload?.kind === "video" && original && (
        <VideoCutter original={original} length={upload.seconds ?? 0} view={view} busy={busy !== null} onCut={cut} />
      )}

      {ready && (
        <div className="grid gap-1.5">
          {ready.file.endsWith(".mp4") ? (
            <video
              key={ready.file}
              controls
              playsInline
              preload="metadata"
              aria-label="Video for the report"
              poster={api.mediaAddress(reportId, ready.file.replace(".mp4", ".jpg"))}
              src={api.mediaAddress(reportId, ready.file)}
              className="max-h-80 max-w-full rounded-md"
            />
          ) : (
            <img src={api.mediaAddress(reportId, ready.file)} alt="For the report" className="max-h-80 max-w-full rounded-md" />
          )}
          {ready.message && <p className="text-sm text-amber-900">{ready.message}</p>}
          {ready.added_bytes > 0 && <p className="text-sm text-muted">Adds {fileSize(ready.added_bytes)} to the report</p>}
        </div>
      )}

      {(active || post) && (
        <div className="grid gap-2">
          <div className="flex flex-wrap gap-2" role="radiogroup" aria-label="Source">
            <Choice role="radio" active={source?.own === true} onClick={() => changeSource({ own: true, author: "", link: null })}>
              My own
            </Choice>
            <Choice role="radio" active={source?.own === false} onClick={() => source?.own !== false && changeSource({ own: false, author: "", link: null })}>
              Someone else's
            </Choice>
          </div>
          {source?.own === false && (
            <>
              <div className="grid gap-2 sm:grid-cols-2">
                <Field label="Author" maxLength={200} value={source.author} onChange={(event) => changeSource({ ...source, author: event.target.value })} />
                <Field
                  label="Link (optional)"
                  type="url"
                  inputMode="url"
                  maxLength={1000}
                  placeholder="https://"
                  value={source.link ?? ""}
                  onChange={(event) => changeSource({ ...source, link: event.target.value })}
                />
              </div>
              <p className="text-sm text-muted">Official footage stays protected, even when someone reposts it.</p>
            </>
          )}
          {ready && !named && <p className="text-sm text-amber-900">Say where the file comes from to add it.</p>}
        </div>
      )}
    </fieldset>
  );
}

type VideoCutterProps = { original: string; length: number; view: ReportView | null; busy: boolean; onCut: (cut: VideoCut) => void };

function VideoCutter({ original, length, view, busy, onCut }: VideoCutterProps) {
  const player = useRef<HTMLVideoElement>(null);
  const [byLine, setByLine] = useState(view?.kind === "lap");
  const [start, setStart] = useState("0");
  const [end, setEnd] = useState(String(Math.floor(Math.min(length, 30) * 10) / 10));
  const [line, setLine] = useState("");
  const [driver, setDriver] = useState<string | null>(null);
  const [unplayable, setUnplayable] = useState(false);

  const lap = view?.kind === "lap" ? view : null;
  const aligned = byLine && lap !== null;
  const wanted = ((): VideoCut | null => {
    if (aligned) {
      const at = seconds(line);
      return at !== null && driver && lap.drivers.includes(driver) ? { line: at, driver, view: lap } : null;
    }
    const [from, to] = [seconds(start), seconds(end)];
    return from !== null && to !== null && to > from ? { start: from, end: to } : null;
  })();

  function now(set: (value: string) => void) {
    if (player.current) set(player.current.currentTime.toFixed(2));
  }

  return (
    <div className="grid min-w-0 gap-3">
      <video ref={player} controls playsInline preload="metadata" aria-label="Your video" src={original} className="max-h-80 max-w-full rounded-md" onError={() => setUnplayable(true)} />
      {unplayable && <p className="text-sm text-amber-900">This browser cannot play the file, but it can still be cut. Type the times.</p>}
      {lap && (
        <div className="flex flex-wrap gap-2" role="radiogroup" aria-label="How to cut">
          <Choice role="radio" active={aligned} onClick={() => setByLine(true)}>
            From the start line
          </Choice>
          <Choice role="radio" active={!aligned} onClick={() => setByLine(false)}>
            Start and end
          </Choice>
        </div>
      )}
      {aligned ? (
        <>
          <p className="text-sm text-muted">Pause when the car crosses the start line. The cut then follows the metres chosen above.</p>
          <TimeField label="Line crossed at (s)" value={line} onChange={setLine} onNow={() => now(setLine)} />
          <div className="flex flex-wrap items-center gap-2" role="radiogroup" aria-label="Driver in the video">
            <span className="text-sm text-ink">Driver in the video</span>
            {lap.drivers.map((code) => (
              <Choice key={code} role="radio" active={code === driver} onClick={() => setDriver(code)}>
                {code}
              </Choice>
            ))}
          </div>
        </>
      ) : (
        <div className="flex flex-wrap gap-3">
          <TimeField label="Start (s)" value={start} onChange={setStart} onNow={() => now(setStart)} />
          <TimeField label="End (s)" value={end} onChange={setEnd} onNow={() => now(setEnd)} />
        </div>
      )}
      <Button className="min-h-10 w-fit" loading={busy} disabled={!wanted} onClick={() => wanted && onCut(wanted)}>
        Cut video
      </Button>
    </div>
  );
}

function TimeField({ label, value, onChange, onNow }: { label: string; value: string; onChange: (value: string) => void; onNow: () => void }) {
  return (
    <div className="flex items-end gap-2">
      <div className="w-36">
        <Field label={label} inputMode="decimal" value={value} onChange={(event) => onChange(event.target.value)} />
      </div>
      <Button className="min-h-10" aria-label={`${label}: use the current time`} onClick={onNow}>
        Now
      </Button>
    </div>
  );
}

function NetworkSearch({ reportId, onChoose }: { reportId: string; onChoose: (post: MediaPost) => void }) {
  const [words, setWords] = useState("");
  const [found, setFound] = useState<MediaSearch | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const latest = useRef(0);

  useEffect(() => {
    look(null);
    return () => {
      latest.current += 1;
    };
  }, []);

  async function look(asked: string | null) {
    const request = ++latest.current;
    setLoading(true);
    setError(null);
    try {
      const result = await api.searchMedia(reportId, asked);
      if (request !== latest.current) return;
      setFound(result);
      setWords(result.words);
    } catch (reason) {
      if (request === latest.current) setError(reason instanceof Error ? reason.message : String(reason));
    } finally {
      if (request === latest.current) setLoading(false);
    }
  }

  return (
    <div className="grid min-w-0 gap-3">
      <div className="flex items-end gap-2">
        <div className="min-w-0 flex-1">
          <Field
            label="Hashtag or words"
            maxLength={200}
            value={words}
            onChange={(event) => setWords(event.target.value)}
            onKeyDown={(event) => event.key === "Enter" && look(words || null)}
          />
        </div>
        <Button className="min-h-10" loading={loading} onClick={() => look(words || null)}>
          Search
        </Button>
      </div>
      {error && (
        <p className="text-sm text-red-800" role="alert">
          {error}
        </p>
      )}
      {found?.messages.map((message) => (
        <p key={message} className="text-sm text-amber-900">
          {message}
        </p>
      ))}
      {loading && !found && (
        <p className="text-sm text-muted" role="status">
          Searching…
        </p>
      )}
      {found && found.posts.length === 0 && <p className="text-sm text-muted">No posts with an image or a video around this session.</p>}
      {found && found.posts.length > 0 && (
        <ul className="grid max-h-[28rem] gap-2 overflow-y-auto sm:grid-cols-2" aria-label="Posts">
          {found.posts.map((post) => (
            <li key={post.link} className="grid min-w-0 content-start gap-2 rounded-md border border-line p-2">
              <img src={post.preview} alt="" loading="lazy" referrerPolicy="no-referrer" className="h-36 w-full rounded-md bg-slate-100 object-contain" />
              <p className="break-words text-xs text-muted">
                {post.kind === "video" ? "Video" : "Image"} · {post.network} · {new Date(post.published_at).toLocaleString([], { dateStyle: "medium", timeStyle: "short" })}
              </p>
              <p className="break-words text-sm font-medium text-ink">{post.author}</p>
              <p className="line-clamp-3 break-words text-sm text-ink">{post.text}</p>
              <div className="flex flex-wrap items-center gap-3">
                <Button className="min-h-10" onClick={() => onChoose(post)}>
                  Use this post
                </Button>
                <a className={linkClass} href={post.link} target="_blank" rel="noopener noreferrer">
                  Open <ExternalLink className="h-4 w-4" aria-hidden="true" />
                </a>
              </div>
            </li>
          ))}
        </ul>
      )}
      {found && (
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
          <span className="text-sm text-muted">Search on</span>
          {found.links.map(([name, link]) => (
            <a key={name} className={linkClass} href={link} target="_blank" rel="noopener noreferrer">
              {name}
            </a>
          ))}
        </div>
      )}
    </div>
  );
}
