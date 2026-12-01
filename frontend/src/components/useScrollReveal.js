import { useEffect } from "react";

export default function useScrollReveal(page) {
  useEffect(() => {
    if (page !== "home" || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const cards = document.querySelectorAll(".feature-card, .step-card");
    const observer = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        entry.target.classList.add("botanical-reveal");
        observer.unobserve(entry.target);
      }
    }, { threshold: 0.15 });
    cards.forEach((card, index) => {
      card.style.setProperty("--reveal-delay", `${(index % 3) * 70}ms`);
      observer.observe(card);
    });
    return () => observer.disconnect();
  }, [page]);
}
