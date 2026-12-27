"use client";

import React from "react";
import { FeatureUpgradePage } from "@/components/dashboard/FeatureUpgradePage";

export interface LockedFeaturePreviewProps {
  icon: React.ComponentType<{ className?: string }>;
  badgeText?: string;
  title: string;
  description: string;
  ctaText: string;
  onUpgrade: () => void;
  children: React.ReactNode;
  benefits?: string[];
  className?: string;
}

/**
 * Backward-compatible wrapper delegating to the deliberate unblurred FeatureUpgradePage.
 */
export function LockedFeaturePreview({
  icon,
  badgeText = "Premium Feature",
  title,
  description,
  ctaText,
  onUpgrade,
  children,
  benefits = [],
  className = "",
}: LockedFeaturePreviewProps) {
  return (
    <FeatureUpgradePage
      icon={icon}
      badgeText={badgeText}
      title={title}
      description={description}
      benefits={benefits}
      primaryCtaLabel={ctaText}
      onPrimaryCta={onUpgrade}
      className={className}
    >
      {children}
    </FeatureUpgradePage>
  );
}

export default LockedFeaturePreview;
