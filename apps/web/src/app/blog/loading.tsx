import React from "react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";

export default function BlogLoading() {
  return (
    <div className="flex flex-col min-h-screen bg-[#EFF5FF]">
      <Navbar />
      <main className="flex-1">
        <div className="bg-gradient-to-b from-[#DCE7F5]/60 to-[#EFF5FF] border-b border-[#DCE7F5] py-12 sm:py-16">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-4">
            <div className="h-6 w-44 rounded-full bg-white/80 animate-pulse motion-reduce:animate-none" />
            <div className="h-10 w-3/4 max-w-xl rounded-xl bg-white/80 animate-pulse motion-reduce:animate-none" />
            <div className="h-5 w-2/3 max-w-lg rounded-lg bg-white/70 animate-pulse motion-reduce:animate-none" />
          </div>
        </div>

        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 sm:py-12 space-y-8">
          <div className="h-28 rounded-2xl bg-white border border-[#DCE7F5] animate-pulse motion-reduce:animate-none" />
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {Array.from({ length: 6 }).map((_, idx) => (
              <div
                key={idx}
                className="rounded-2xl bg-white border border-[#DCE7F5] overflow-hidden p-5 space-y-4"
              >
                <div className="aspect-[16/9] rounded-xl bg-[#DCE7F5]/60 animate-pulse motion-reduce:animate-none" />
                <div className="h-4 w-24 rounded bg-[#DCE7F5]/70 animate-pulse motion-reduce:animate-none" />
                <div className="h-6 w-4/5 rounded bg-[#DCE7F5]/70 animate-pulse motion-reduce:animate-none" />
                <div className="h-4 w-full rounded bg-[#DCE7F5]/50 animate-pulse motion-reduce:animate-none" />
              </div>
            ))}
          </div>
        </div>
      </main>
      <Footer />
    </div>
  );
}
