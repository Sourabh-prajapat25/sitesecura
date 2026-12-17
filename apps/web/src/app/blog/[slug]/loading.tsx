import React from "react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";

export default function BlogArticleLoading() {
  return (
    <div className="flex flex-col min-h-screen bg-[#EFF5FF]">
      <Navbar />
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8 sm:py-12 space-y-8">
        <div className="h-5 w-64 rounded bg-white/80 animate-pulse motion-reduce:animate-none" />
        <div className="bg-white rounded-3xl border border-[#DCE7F5] p-6 sm:p-10 space-y-6">
          <div className="h-6 w-32 rounded-full bg-[#EFF5FF] animate-pulse motion-reduce:animate-none" />
          <div className="h-10 w-5/6 rounded-xl bg-[#DCE7F5]/60 animate-pulse motion-reduce:animate-none" />
          <div className="h-5 w-2/3 rounded-lg bg-[#DCE7F5]/50 animate-pulse motion-reduce:animate-none" />
          <div className="aspect-[16/9] rounded-2xl bg-[#DCE7F5]/60 animate-pulse motion-reduce:animate-none" />
          <div className="space-y-3 pt-4">
            <div className="h-4 w-full rounded bg-[#DCE7F5]/50 animate-pulse motion-reduce:animate-none" />
            <div className="h-4 w-11/12 rounded bg-[#DCE7F5]/50 animate-pulse motion-reduce:animate-none" />
            <div className="h-4 w-4/5 rounded bg-[#DCE7F5]/50 animate-pulse motion-reduce:animate-none" />
          </div>
        </div>
      </main>
      <Footer />
    </div>
  );
}
