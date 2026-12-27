import React from "react";
import { Metadata } from "next";
import { notFound } from "next/navigation";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { JsonLd } from "@/components/JsonLd";
import { DocsArticleLayout } from "@/components/docs/DocsArticleLayout";
import {
  getAllArticles,
  getArticle,
  getPrevNextArticles,
} from "@/components/docs/docsArticles";
import { getSiteUrl, buildSocialMetadata } from "@/lib/seo";
import { buildDynamicDocsOgPath } from "@/lib/og/dynamicOgHelpers";

interface PageProps {
  params: {
    category: string;
    slug: string;
  };
}

export function generateStaticParams() {
  const articles = getAllArticles();
  return articles.map((article) => ({
    category: article.category,
    slug: article.slug,
  }));
}

export function generateMetadata({ params }: PageProps): Metadata {
  const article = getArticle(params.category, params.slug);

  if (!article) {
    return {
      title: { absolute: "Article Not Found | SiteSecura Docs" },
      description: "The requested documentation guide could not be located.",
      robots: { index: false, follow: false },
    };
  }

  const resolvedTitle = article.seoTitle || `${article.title} | SiteSecura Docs`;
  const dynamicDocsImage = buildDynamicDocsOgPath(article.category, article.slug);

  return buildSocialMetadata({
    title: resolvedTitle,
    description: article.description,
    path: `/docs/${article.category}/${article.slug}`,
    preset: "docs",
    type: "article",
    image: dynamicDocsImage,
    imageAlt: article.title,
    absoluteTitle: true,
  });
}

export default function DocArticlePage({ params }: PageProps) {
  const article = getArticle(params.category, params.slug);

  if (!article) {
    notFound();
  }

  const siteUrl = getSiteUrl();
  const articleUrl = `${siteUrl}/docs/${article.category}/${article.slug}`;
  const { prev, next } = getPrevNextArticles(params.category, params.slug);

  const DOCS_SECTION_ANCHORS: Record<string, string> = {
    "getting-started": "getting-started",
    "security-checks": "security-checks-catalog",
    monitoring: "monitoring-and-alerts",
    agency: "agency-and-whitelabeling",
  };
  const categoryAnchor = DOCS_SECTION_ANCHORS[article.category] || article.category;

  const breadcrumbsSchema = {
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    itemListElement: [
      {
        "@type": "ListItem",
        position: 1,
        name: "Home",
        item: siteUrl,
      },
      {
        "@type": "ListItem",
        position: 2,
        name: "Documentation",
        item: `${siteUrl}/docs`,
      },
      {
        "@type": "ListItem",
        position: 3,
        name: article.categoryTitle,
        item: `${siteUrl}/docs#${categoryAnchor}`,
      },
      {
        "@type": "ListItem",
        position: 4,
        name: article.title,
        item: articleUrl,
      },
    ],
  };

  const techArticleSchema = {
    "@context": "https://schema.org",
    "@type": "TechArticle",
    headline: article.title,
    description: article.description,
    url: articleUrl,
    datePublished: article.lastUpdated,
    dateModified: article.lastUpdated,
    author: {
      "@type": "Organization",
      name: "SiteSecura Security Engineering",
      url: siteUrl,
    },
    publisher: {
      "@type": "Organization",
      name: "SiteSecura",
      url: siteUrl,
    },
    inLanguage: "en-US",
  };

  return (
    <div className="flex flex-col min-h-screen bg-[#F7F9FC]">
      <Navbar />

      <JsonLd data={breadcrumbsSchema} />
      <JsonLd data={techArticleSchema} />

      <div className="flex-1">
        <DocsArticleLayout
          article={article}
          prevArticle={prev}
          nextArticle={next}
        />
      </div>

      <Footer />
    </div>
  );
}
