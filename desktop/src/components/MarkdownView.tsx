import * as React from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import rehypeHighlight from "rehype-highlight";
import { Check, Copy } from "lucide-react";
import { copyText } from "@/lib/utils";
import { bridge } from "@/lib/bridge";

function nodeToText(node: React.ReactNode): string {
  if (node == null || typeof node === "boolean") return "";
  if (typeof node === "string" || typeof node === "number") return String(node);
  if (Array.isArray(node)) return node.map(nodeToText).join("");
  if (React.isValidElement(node)) return nodeToText((node.props as any)?.children);
  return "";
}

function CopyButton({ text, label }: { text: string; label?: string }) {
  const [copied, setCopied] = React.useState(false);
  return (
    <button
      onClick={async () => {
        if (await copyText(text)) {
          setCopied(true);
          setTimeout(() => setCopied(false), 1600);
        }
      }}
      className="inline-flex items-center gap-1 rounded-lg bg-black/5 px-2.5 py-1 text-[11px] font-bold text-foreground/70 transition-colors hover:bg-black/10"
    >
      {copied ? <Check className="h-3 w-3 text-emerald-400" /> : <Copy className="h-3 w-3" />}
      {copied ? "已复制" : label || "复制"}
    </button>
  );
}

const LANG_LABEL: Record<string, string> = {
  powershell: "PowerShell",
  ps1: "PowerShell",
  bash: "Bash",
  sh: "Shell",
  shell: "Shell",
  zsh: "Shell",
  json: "JSON",
  js: "JavaScript",
  javascript: "JavaScript",
  ts: "TypeScript",
  python: "Python",
  sql: "SQL",
  yaml: "YAML",
  yml: "YAML",
  ini: "INI",
  conf: "Config",
  text: "文本",
};

function CodeBlock({ children, raw, lang }: { children: React.ReactNode; raw: string; lang: string }) {
  return (
    <div className="group my-4 overflow-hidden rounded-xl border border-white/60 bg-secondary">
      <div className="flex items-center justify-between border-b border-white/60 px-3 py-2">
        <div className="flex items-center gap-2">
          <span className="flex gap-1.5">
            <i className="h-2.5 w-2.5 rounded-full bg-black/20" />
            <i className="h-2.5 w-2.5 rounded-full bg-black/30" />
            <i className="h-2.5 w-2.5 rounded-full bg-black/40" />
          </span>
          <span className="text-[11px] font-bold uppercase tracking-wider text-muted-foreground">
            {LANG_LABEL[lang] || lang || "代码"}
          </span>
        </div>
        <CopyButton text={raw} />
      </div>
      <pre className="scroll-thin">{children}</pre>
    </div>
  );
}

export function MarkdownView({ markdown }: { markdown: string }) {
  return (
    <div className="md-body">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        rehypePlugins={[[rehypeHighlight, { detect: true, ignoreMissing: true }]]}
        components={{
          pre({ children }) {
            const codeEl = React.Children.toArray(children)[0];
            const className = React.isValidElement(codeEl)
              ? ((codeEl.props as any)?.className as string) || ""
              : "";
            const match = /language-([\w-]+)/.exec(className);
            const raw = nodeToText(codeEl);
            return (
              <CodeBlock raw={raw} lang={match ? match[1] : ""}>
                {children}
              </CodeBlock>
            );
          },
          a({ href, children }) {
            return (
              <a
                href={href}
                onClick={(e) => {
                  e.preventDefault();
                  if (href) {
                    if (bridge) bridge.openExternal(href);
                    else window.open(href, "_blank", "noopener");
                  }
                }}
              >
                {children}
              </a>
            );
          },
        }}
      >
        {markdown}
      </ReactMarkdown>
    </div>
  );
}
