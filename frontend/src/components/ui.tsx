import type { ReactNode } from "react";

export function RoleBadge({ role }: { role: string }) {
  return <span className={`badge badge-role badge-${role}`}>{role}</span>;
}

export function PermissionBadge({ code }: { code: string }) {
  return <span className="badge badge-permission">{code}</span>;
}

export function Alert({
  kind,
  title,
  children,
}: {
  kind: "success" | "error" | "info" | "warning";
  title: string;
  children?: ReactNode;
}) {
  return (
    <div className={`alert alert-${kind}`} role="status">
      <div className="alert-title">{title}</div>
      {children ? <div className="alert-body">{children}</div> : null}
    </div>
  );
}
