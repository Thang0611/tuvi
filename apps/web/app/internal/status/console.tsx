"use client";

import { useEffect, useEffectEvent, useRef, useState, type FormEvent, type ReactNode } from "react";
import { parseStatus, type SystemStatus, type ServiceStatus } from "../../../lib/status";
import { basicHeader } from "../../../lib/signin";
import { useMounted } from "../../loaded";
import { Brand, Icon } from "../../symbols";

const labels: Record<ServiceStatus, string> = {
  healthy: "Hoạt động tốt", degraded: "Suy giảm", unavailable: "Không khả dụng",
  starting: "Đang khởi động", unknown: "Chưa xác định",
};
const services = { api: "API", database: "PostgreSQL", redis: "Redis", worker: "Celery Worker" };
const keys = Object.keys(services) as (keyof typeof services)[];
const environments = { local: "Cục bộ", test: "Kiểm thử", production: "Chính thức" };
const schema = { compatible: "Tương thích", incompatible: "Không tương thích", unknown: "Chưa xác định" };
const time = new Intl.DateTimeFormat("vi-VN", {
  timeZone: "Asia/Ho_Chi_Minh", timeStyle: "medium", dateStyle: "short"
});
function stamp(value: string) {
  return <time dateTime={value}>{time.format(new Date(value))}</time>;
}

function Report({ data }: { data: SystemStatus }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const { services: state, build } = data;
  const ok = data.status === "healthy";
  const last = state.worker.last_success_at;
  const notes = {
    api: "Giao tiếp với ứng dụng",
    database: "Lược đồ dữ liệu · " + schema[state.database.schema],
    redis: "Bộ nhớ đệm và hàng đợi",
    worker: last ? <>Lần xử lý thành công gần nhất · {stamp(last)}</> :
      state.worker.status === "unknown" ? "Chưa xác định được lần xử lý thành công gần nhất" :
      "Chưa có lần xử lý thành công trong phiên",
  };
  return <>
    <section className={ok ? "summary" : "summary warning"}>
      <Icon name={ok ? "shield" : "alert"}/>
      <div>
        <h2>{ok ? "Tất cả dịch vụ hoạt động tốt" : "Hệ thống cần kiểm tra"}</h2>
        <p>{ok ? "Tự cập nhật mỗi 30 giây" :
          keys.filter(key => state[key].status === "healthy").length + "/4 dịch vụ hoạt động tốt"}</p>
      </div>
      <div className="timestamp">Kiểm tra lúc (GMT+7)<br/>{stamp(data.checked_at)}</div>
    </section>
    <section aria-labelledby="services-title" className="panel">
      <h2 id="services-title">Dịch vụ</h2>
      <ul>{keys.map(key=><li key={key} data-service={key} data-status={state[key].status}>
        <span className="tile"><Icon name={key}/></span>
        <div><strong>{services[key]}</strong><p>{notes[key]}</p></div>
        <span className="badge">{labels[state[key].status]}</span>
      </li>)}</ul>
    </section>
    <footer>
      <div>{environments[build.environment]} · Bản dựng <code>{build.commit.slice(0,8)}</code></div>
      <button className="plain" onClick={()=>dialog.current?.showModal()}>Chi tiết bản dựng <Icon name="arrow"/></button>
    </footer>
    <dialog ref={dialog} aria-labelledby="build-title">
      <h2 id="build-title">Chi tiết bản dựng</h2>
      <p>Môi trường · {environments[build.environment]}</p>
      <p>Mã commit Git</p><code>{build.commit}</code>
      <button className="primary" onClick={()=>dialog.current?.close()}>Đóng</button>
    </dialog>
  </>;
}

export default function Console({ illustration }: { illustration: ReactNode }) {
  const [data,setData] = useState<SystemStatus | null>(null);
  const mounted = useMounted();
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState("");
  const [offline,setOffline] = useState(false);
  const [invalid,setInvalid] = useState<"account" | "password" | null>(null);
  const [visible,setVisible] = useState(false);
  const credentials = useRef("");
  const active = useRef<AbortController | null>(null);
  const user = useRef<HTMLInputElement>(null);
  const password = useRef<HTMLInputElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);

  function clear() {
    active.current?.abort();
    active.current = null;
    credentials.current = "";
    if (password.current) password.current.value = "";
    setData(null);
    setOffline(false);
    setVisible(false);
    setInvalid(null);
    setBusy(false);
    setError("");
  }

  useEffect(() => {
    // Back/forward cache can preserve a mounted page after navigation.
    window.addEventListener("pagehide", clear);
    return () => {
      window.removeEventListener("pagehide", clear);
      credentials.current = "";
      active.current?.abort();
      active.current = null;
    };
  }, []);

  async function load() {
    if (active.current || !credentials.current) return;
    const controller = new AbortController();
    active.current = controller;
    setBusy(true);
    setError("");
    const timer = window.setTimeout(()=>controller.abort(), 4500);
    try {
      const response = await fetch("/v1/internal/status", {
        headers: { Authorization: credentials.current }, cache: "no-store",
        credentials: "omit", redirect: "error", signal: controller.signal,
      });
      if (active.current !== controller) return;
      if (response.status === 401 || response.status === 403) {
        clear();
        setError(response.status === 401 ? "Tài khoản hoặc mật khẩu chưa đúng." :
          "Tài khoản không có quyền xem trạng thái hệ thống.");
        requestAnimationFrame(()=>user.current?.focus());
        return;
      }
      if (!response.ok) throw new Error();
      const next = parseStatus(await response.json());
      if (!next) throw new Error();
      if (active.current !== controller) return;
      if (!data) requestAnimationFrame(()=>heading.current?.focus());
      setOffline(false);
      setData(next);
    } catch {
      if (active.current === controller) {
        if (!data && !offline) {
          clear();
          setError("Không thể kết nối với API. Hãy nhập lại mật khẩu và thử lại.");
          requestAnimationFrame(()=>password.current?.focus());
          return;
        }
        setData(null);
        setOffline(true);
        requestAnimationFrame(()=>heading.current?.focus());
      }
    } finally {
      window.clearTimeout(timer);
      if (active.current === controller) {
        active.current = null;
        setBusy(false);
      }
    }
  }

  // Read only while visible. Failed requests require an explicit retry.
  const refresh = useEffectEvent(() => {
    if (!document.hidden) void load();
  });
  useEffect(() => {
    if (!data) return;
    const onVisible = () => refresh();
    const timer = window.setTimeout(onVisible, 30000);
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      window.clearTimeout(timer);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [data]);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (active.current) return;
    const account = user.current?.value.trim() || "";
    const secret = password.current?.value || "";
    const result = basicHeader(account, secret);
    if ("field" in result) {
      setInvalid(result.field);
      setError(result.message);
      (result.field === "account" ? user : password).current?.focus();
      return;
    }
    setInvalid(null);
    credentials.current = result.header;
    if (password.current) password.current.value = "";
    setVisible(false);
    void load();
  }

  if (!data && !offline) return <main className="center">
    <section className="login">
      {illustration}
      <form method="post" onSubmit={submit} noValidate>
        <div className="eyebrow"><span/> Quản trị hệ thống</div>
        <h1>Đăng nhập nội bộ</h1>
        <p>Dùng tài khoản quản trị để kiểm tra trạng thái các dịch vụ.</p>
        <label htmlFor="account">Tài khoản</label>
        <div className="field"><Icon name="user"/>
          <input id="account" aria-invalid={invalid === "account"} aria-describedby={invalid === "account" ? "signin-error" : undefined} ref={user} placeholder="Nhập tài khoản" required maxLength={96}
            autoCapitalize="none" autoComplete="username" spellCheck={false} readOnly={busy}/>
        </div>
        <label htmlFor="password">Mật khẩu</label>
        <div className="field"><Icon name="lock"/>
          <input id="password" aria-invalid={invalid === "password"} aria-describedby={invalid === "password" ? "signin-error" : undefined} type={visible ? "text":"password"} ref={password}
            placeholder="Nhập mật khẩu" required maxLength={192} autoComplete="current-password" readOnly={busy}/>
          <button className="plain" type="button" aria-label={visible ? "Ẩn mật khẩu":"Hiện mật khẩu"}
            onClick={()=>setVisible(!visible)}><Icon name={visible ? "hide":"eye"}/></button>
        </div>
        {error && <div className="error" id="signin-error" role="alert">{error}</div>}
        <button disabled={!mounted || busy} type="submit" className="primary">{busy ? "Đang kiểm tra…" : "Đăng nhập"}<Icon name="arrow"/></button>
        <small><Icon name="shield"/>Phiên kết thúc khi tải lại hoặc rời trang.</small>
      </form>
    </section>
  </main>;

  return <>
    <header><div className="wrap"><Brand/>
      <button className="plain" onClick={()=>{clear();requestAnimationFrame(()=>user.current?.focus())}}>Đăng xuất <Icon name="logout"/></button>
    </div></header>
    <main className="wrap dashboard">
      <div className="row"><h1 ref={heading} tabIndex={-1}>Trạng thái hệ thống</h1>
        <button className="primary" disabled={busy} onClick={load}>
          <Icon name="refresh"/>{busy ? "Đang kiểm tra…" : offline ? "Thử lại":"Làm mới"}
        </button>
      </div>
      <div role="status" className="sr">
        {busy ? "Đang tải trạng thái" : data ? labels[data.status] + " " + time.format(new Date(data.checked_at)) : ""}
      </div>
      {data ? <Report data={data}/> : <section role="alert" className="summary warning">
        <Icon name="alert"/><div><h2>Không thể kết nối với API</h2>
        <p>Chưa có dữ liệu trạng thái. Hãy kiểm tra kết nối và thử lại.</p></div>
      </section>}
    </main>
  </>;
}
