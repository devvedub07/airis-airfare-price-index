import React from "react";

export function PageLoading({ label }) {
  return (
    <div className="state-msg" role="status">
      {label}
    </div>
  );
}

export function PageError({ eyebrow, title, dek, error }) {
  return (
    <>
      <div className="page-head">
        <div className="page-eyebrow">{eyebrow}</div>
        <h1 className="page-title">{title}</h1>
        {dek ? <p className="page-dek">{dek}</p> : null}
      </div>
      <div className="panel" role="alert">
        <div className="state-msg">
          Could not load this page. The API should be running on port 8833, and the
          database seeded with <code>python -m backend.seed</code>.
          <br />
          <span className="state-error">{error}</span>
        </div>
      </div>
    </>
  );
}
