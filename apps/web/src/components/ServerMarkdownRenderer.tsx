import React from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Terminal } from "lucide-react";
import { resolveMediaUrl } from "@/lib/utils";
import {
  slugify,
  extractTextFromNode,
  isSafeMarkdownUrl,
  hasTopLevelMarkdownH1,
  resolveMarkdownHeadingLevel,
} from "@/components/blog/blogUtils";
import { CodeBlockCopyButton } from "@/components/blog/CodeBlockCopyButton";

export interface ServerMarkdownRendererProps {
  content: string;
  className?: string;
  theme?: "light" | "dark";
  variant?: "article" | "compact";
  allowH1?: boolean;
  headingOffset?: number;
}

function ServerCodeBlock({
  code,
  language,
  variant = "article",
}: {
  code: string;
  language?: string;
  variant?: "article" | "compact";
}) {
  const isCompact = variant === "compact";
  const displayLang = language ? language.toUpperCase() : "CODE";

  return (
    <div
      className={`bg-slate-950 border border-slate-800 rounded-2xl overflow-hidden shadow-sm max-w-full min-w-0 group ${
        isCompact ? "my-2.5" : "my-6"
      }`}
    >
      <div
        className={`flex items-center justify-between bg-slate-900 border-b border-slate-800 ${
          isCompact ? "px-3 py-1.5 text-[11px]" : "px-4 py-2 text-xs"
        }`}
      >
        <div className="flex items-center gap-1.5 text-slate-300 font-mono font-semibold text-[10px] tracking-wider">
          <Terminal className="w-3 h-3 text-[#60A5FA]" aria-hidden="true" />
          <span>{displayLang}</span>
        </div>
        <CodeBlockCopyButton code={code} />
      </div>
      <div
        role="region"
        tabIndex={0}
        aria-label={`${displayLang} code example`}
        className={`${
          isCompact ? "p-3" : "p-4"
        } overflow-x-auto max-w-full focus:outline-none focus:ring-2 focus:ring-inset focus:ring-[#60A5FA]`}
      >
        <pre
          className={`${
            isCompact ? "text-xs" : "text-[13px]"
          } font-mono text-slate-100 leading-relaxed whitespace-pre`}
        >
          <code>{code}</code>
        </pre>
      </div>
    </div>
  );
}

export function ServerMarkdownRenderer({
  content,
  className = "",
  theme = "light",
  variant = "article",
  allowH1 = false,
  headingOffset,
}: ServerMarkdownRendererProps) {
  if (!content) return null;

  const isDark = theme === "dark";
  const isCompact = variant === "compact";
  const hasTopH1 = hasTopLevelMarkdownH1(content);
  const headingOpts = { allowH1, headingOffset, hasTopLevelH1: hasTopH1 };
  const H1Tag = resolveMarkdownHeadingLevel(1, headingOpts);
  const H2Tag = resolveMarkdownHeadingLevel(2, headingOpts);
  const H3Tag = resolveMarkdownHeadingLevel(3, headingOpts);
  const H4Tag = resolveMarkdownHeadingLevel(4, headingOpts);

  return (
    <div
      className={`markdown-content min-w-0 max-w-full leading-relaxed ${
        isDark ? "text-slate-200" : "text-[#475467]"
      } ${isCompact ? "text-xs space-y-2" : "space-y-4"} ${className}`}
    >
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        urlTransform={(url) => (isSafeMarkdownUrl(url) ? url : "")}
        components={{
          h1: ({ children }) => {
            if (isCompact) {
              return (
                <H1Tag
                  className={`text-sm sm:text-base font-bold tracking-tight mt-3 mb-1.5 ${
                    isDark ? "text-white" : "text-[#101828]"
                  }`}
                >
                  {children}
                </H1Tag>
              );
            }
            const rawText = extractTextFromNode(children);
            const id = slugify(rawText) || "section";
            return (
              <H1Tag
                id={H1Tag === "h2" ? id : undefined}
                className={`scroll-mt-24 text-2xl sm:text-3xl font-extrabold tracking-tight mt-8 mb-4 ${
                  isDark ? "text-white" : "text-[#101828]"
                }`}
              >
                {children}
              </H1Tag>
            );
          },
          h2: ({ children }) => {
            if (isCompact) {
              return (
                <H2Tag
                  className={`text-xs sm:text-sm font-bold tracking-tight mt-2.5 mb-1 ${
                    isDark ? "text-white" : "text-[#101828]"
                  }`}
                >
                  {children}
                </H2Tag>
              );
            }
            const rawText = extractTextFromNode(children);
            const id = slugify(rawText) || "section";
            return (
              <H2Tag
                id={id}
                className={`group scroll-mt-24 text-xl sm:text-2xl font-bold tracking-tight mt-9 mb-3 flex items-center gap-2 ${
                  isDark ? "text-white" : "text-[#101828]"
                }`}
              >
                <span>{children}</span>
                <a
                  href={`#${id}`}
                  aria-label={`Direct link to ${rawText}`}
                  className="opacity-0 group-hover:opacity-100 focus:opacity-100 text-[#155EEF] hover:text-[#1D4ED8] transition-opacity text-base font-normal"
                >
                  #
                </a>
              </H2Tag>
            );
          },
          h3: ({ children }) => {
            if (isCompact) {
              return (
                <H3Tag
                  className={`text-xs font-bold tracking-tight mt-2 mb-1 ${
                    isDark ? "text-slate-100" : "text-[#101828]"
                  }`}
                >
                  {children}
                </H3Tag>
              );
            }
            const rawText = extractTextFromNode(children);
            const id = slugify(rawText);
            return (
              <H3Tag
                id={id || undefined}
                className={`group scroll-mt-24 text-lg sm:text-xl font-bold tracking-tight mt-7 mb-2.5 flex items-center gap-2 ${
                  isDark ? "text-slate-100" : "text-[#101828]"
                }`}
              >
                <span>{children}</span>
                {id && (
                  <a
                    href={`#${id}`}
                    aria-label={`Direct link to ${rawText}`}
                    className="opacity-0 group-hover:opacity-100 focus:opacity-100 text-[#155EEF] hover:text-[#1D4ED8] transition-opacity text-sm font-normal"
                  >
                    #
                  </a>
                )}
              </H3Tag>
            );
          },
          h4: ({ children }) => (
            <H4Tag
              className={`${
                isCompact ? "text-xs font-semibold mt-1.5 mb-1" : "text-base font-semibold mt-5 mb-2"
              } ${isDark ? "text-slate-200" : "text-[#101828]"}`}
            >
              {children}
            </H4Tag>
          ),
          p: ({ children }) => (
            <p
              className={`${
                isCompact ? "text-xs leading-relaxed mb-2 last:mb-0" : "text-base leading-[1.75] mb-4"
              } ${isDark ? "text-slate-300" : "text-[#475467]"}`}
            >
              {children}
            </p>
          ),
          ul: ({ children }) => (
            <ul
              className={`list-disc ${
                isCompact ? "pl-5 mb-2 space-y-1 text-xs" : "pl-6 mb-4 space-y-2 text-base"
              } ${isDark ? "text-slate-300" : "text-[#475467]"}`}
            >
              {children}
            </ul>
          ),
          ol: ({ children }) => (
            <ol
              className={`list-decimal ${
                isCompact ? "pl-5 mb-2 space-y-1 text-xs" : "pl-6 mb-4 space-y-2 text-base"
              } ${isDark ? "text-slate-300" : "text-[#475467]"}`}
            >
              {children}
            </ol>
          ),
          li: ({ children }) => (
            <li className={`leading-[1.7] ${isCompact ? "text-xs" : ""}`}>{children}</li>
          ),
          blockquote: ({ children }) => (
            <blockquote
              className={`border-l-4 rounded-r-xl ${
                isCompact ? "pl-3 py-1.5 my-2 text-xs italic" : "pl-4 py-3 my-5 text-base italic"
              } ${
                isDark
                  ? "border-sky-500 bg-sky-950/30 text-sky-200"
                  : "border-[#155EEF] bg-[#EFF5FF] text-[#101828]"
              }`}
            >
              {children}
            </blockquote>
          ),
          a: ({ href, children, ...props }) => {
            const safe = isSafeMarkdownUrl(href);
            const targetHref = safe && href ? href : "#";
            const isExternal =
              safe && (targetHref.startsWith("http://") || targetHref.startsWith("https://"));

            return (
              <a
                href={targetHref}
                {...(isExternal ? { target: "_blank", rel: "noopener noreferrer" } : {})}
                className={`font-semibold underline underline-offset-2 transition-colors break-words ${
                  isDark ? "text-sky-400 hover:text-sky-300" : "text-[#155EEF] hover:text-[#1D4ED8]"
                }`}
                {...props}
              >
                {children}
              </a>
            );
          },
          code: ({ className: codeClassName, children, ...props }) => {
            const match = /language-(\w+)/.exec(codeClassName || "");
            const language = match ? match[1] : "";
            const codeString = String(children).replace(/\n$/, "");
            const isBlock = Boolean(match) || codeString.includes("\n");

            if (isBlock) {
              return <ServerCodeBlock code={codeString} language={language} variant={variant} />;
            }

            return (
              <code
                className={`px-1.5 py-0.5 rounded font-mono border break-words ${
                  isCompact ? "text-[11px]" : "text-[13px]"
                } ${
                  isDark
                    ? "bg-slate-800 text-sky-300 border-slate-700/70"
                    : "bg-[#F8FAFC] text-[#155EEF] border-[#DCE7F5]"
                }`}
                {...props}
              >
                {children}
              </code>
            );
          },
          table: ({ children }) => (
            <div
              role="region"
              tabIndex={0}
              aria-label="Data table"
              className={`overflow-x-auto max-w-full border rounded-2xl shadow-2xs focus:outline-none focus:ring-2 focus:ring-[#155EEF] ${
                isCompact ? "my-2 text-xs" : "my-6 text-xs sm:text-sm"
              } ${isDark ? "border-slate-800 bg-slate-950" : "border-[#DCE7F5] bg-white"}`}
            >
              <table className="w-full text-left border-collapse">{children}</table>
            </div>
          ),
          thead: ({ children }) => (
            <thead
              className={`border-b font-semibold uppercase tracking-wider text-[11px] ${
                isDark
                  ? "bg-slate-900 border-slate-800 text-slate-400"
                  : "bg-[#F8FAFC] border-[#DCE7F5] text-[#101828]"
              }`}
            >
              {children}
            </thead>
          ),
          tbody: ({ children }) => (
            <tbody
              className={`divide-y ${
                isDark ? "divide-slate-800/80 text-slate-300" : "divide-[#DCE7F5]/70 text-[#475467]"
              }`}
            >
              {children}
            </tbody>
          ),
          th: ({ children }) => <th className={isCompact ? "py-2 px-3" : "py-3 px-4"}>{children}</th>,
          td: ({ children }) => <td className={isCompact ? "py-2 px-3" : "py-3 px-4"}>{children}</td>,
          hr: () => (
            <hr
              className={`${isCompact ? "my-3" : "my-8"} border-t ${
                isDark ? "border-slate-800" : "border-[#DCE7F5]"
              }`}
            />
          ),
          strong: ({ children }) => (
            <strong className={`font-bold ${isDark ? "text-white" : "text-[#101828]"}`}>
              {children}
            </strong>
          ),
          em: ({ children }) => <em className="italic">{children}</em>,
          del: ({ children }) => <del className="line-through opacity-75">{children}</del>,
          img: ({ src, alt, title }) => {
            const safe = isSafeMarkdownUrl(src);
            if (!safe || !src) return null;
            const resolvedSrc = resolveMediaUrl(src);
            return (
              <figure className={isCompact ? "my-2" : "my-6"}>
                <img
                  src={resolvedSrc}
                  alt={alt || "Illustration"}
                  title={title}
                  className={`rounded-xl border max-w-full h-auto shadow-sm mx-auto object-cover ${
                    isDark ? "border-slate-800 bg-slate-900" : "border-slate-200 bg-slate-50"
                  }`}
                  loading="lazy"
                  decoding="async"
                />
                {title && (
                  <figcaption
                    className={`text-center text-xs mt-2 italic ${
                      isDark ? "text-slate-400" : "text-slate-500"
                    }`}
                  >
                    {title}
                  </figcaption>
                )}
              </figure>
            );
          },
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
}

export default ServerMarkdownRenderer;
