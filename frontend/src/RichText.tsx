import { Fragment, ReactNode } from "react";

/** Minimal, XSS-safe renderer for the AI's replies: paragraphs, bullet/numbered lists, **bold**, *italic* and `code`. */
function inline(text: string): ReactNode[] {
  // *italic* only when the asterisks hug the text, so "2 * 3" stays as typed.
  return text.split(/(\*\*[^*]+\*\*|`[^`]+`|\*(?![\s*])[^*]+?(?<!\s)\*)/g).map((part, i) => {
    if (part.length > 4 && part.startsWith("**") && part.endsWith("**")) return <strong key={i}>{inline(part.slice(2, -2))}</strong>;
    if (part.length > 2 && part.startsWith("`") && part.endsWith("`")) return <code key={i}>{part.slice(1, -1)}</code>;
    if (part.length > 2 && part.startsWith("*") && part.endsWith("*")) return <em key={i}>{part.slice(1, -1)}</em>;
    return <Fragment key={i}>{part}</Fragment>;
  });
}

/** A list item may carry indented continuation lines (e.g. a service description under its name). */
function itemLines(item: string): ReactNode[] {
  return item.split("\n").map((ln, i) => (
    <Fragment key={i}>
      {i > 0 && <br />}
      {inline(ln)}
    </Fragment>
  ));
}

export function RichText({ text }: { text: string }) {
  const blocks: ReactNode[] = [];
  let list: { ordered: boolean; items: string[] } | null = null;

  const flush = () => {
    if (!list) return;
    const Tag = list.ordered ? "ol" : "ul";
    blocks.push(
      <Tag key={blocks.length}>
        {list.items.map((it, i) => (
          <li key={i}>{itemLines(it)}</li>
        ))}
      </Tag>,
    );
    list = null;
  };

  for (const raw of text.split("\n")) {
    const line = raw.trim();
    const bullet = line.match(/^[-*•]\s+(.*)/);
    const numbered = line.match(/^\d+[.)]\s+(.*)/);
    if (bullet || numbered) {
      const ordered = !!numbered;
      if (!list || list.ordered !== ordered) {
        flush();
        list = { ordered, items: [] };
      }
      list.items.push((bullet || numbered)![1]);
    } else if (list && line && /^\s/.test(raw)) {
      // Indented line right under a list item: keep it inside that item.
      list.items[list.items.length - 1] += "\n" + line;
    } else {
      flush();
      if (line) blocks.push(<p key={blocks.length}>{inline(line.replace(/^#+\s*/, ""))}</p>);
    }
  }
  flush();
  return <>{blocks}</>;
}
