import React, { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import Icon from "../ui/Icon";

/**
 * Top-bar "Go to a page" search. Typing filters the pages this role can open;
 * Enter (or a click) opens the highlighted one. Ctrl/Cmd+K focuses the box.
 * @param {{ pages: Array<{ path: string, label: string }> }} props
 */
export default function PageSearch({ pages }) {
  const navigate = useNavigate();
  const inputRef = useRef(null);
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);

  const matches = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = q ? pages.filter((p) => p.label.toLowerCase().includes(q)) : pages;
    return list.slice(0, 8);
  }, [pages, query]);

  useEffect(() => {
    const onKey = (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        inputRef.current?.focus();
        setOpen(true);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const go = (page) => {
    if (!page) return;
    navigate(page.path);
    setQuery("");
    setOpen(false);
    inputRef.current?.blur();
  };

  const onKeyDown = (e) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActive((i) => Math.min(i + 1, matches.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActive((i) => Math.max(i - 1, 0));
    } else if (e.key === "Enter") {
      e.preventDefault();
      go(matches[active]);
    } else if (e.key === "Escape") {
      setOpen(false);
      inputRef.current?.blur();
    }
  };

  return (
    <div className="topbar-search page-search" role="search">
      <Icon name="search" size={14} />
      <input
        ref={inputRef}
        type="search"
        value={query}
        placeholder="Go to a page…"
        aria-label="Go to a page"
        aria-expanded={open && matches.length > 0}
        aria-controls="page-search-results"
        aria-autocomplete="list"
        role="combobox"
        onChange={(e) => {
          setQuery(e.target.value);
          setActive(0);
          setOpen(true);
        }}
        onFocus={() => setOpen(true)}
        onBlur={() => setTimeout(() => setOpen(false), 150)}
        onKeyDown={onKeyDown}
      />
      <kbd>Ctrl K</kbd>
      {open && (
        <ul id="page-search-results" className="page-search-results" role="listbox">
          {matches.length === 0 ? (
            <li className="page-search-empty">No page matches “{query}”.</li>
          ) : (
            matches.map((page, i) => (
              <li
                key={page.path}
                role="option"
                aria-selected={i === active}
                className={i === active ? "is-active" : ""}
                onMouseDown={(e) => {
                  e.preventDefault();
                  go(page);
                }}
                onMouseEnter={() => setActive(i)}
              >
                {page.label}
              </li>
            ))
          )}
        </ul>
      )}
    </div>
  );
}
