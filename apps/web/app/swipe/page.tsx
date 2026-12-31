"use client";

import { useState } from "react";
import { Undo2 } from "lucide-react";
import { Brand } from "../../components/Common";
import { SwipeCard } from "../../features/SwipeCard";

const options = [
  {
    group: "Delivery",
    question: "Add order tracking?",
    reason: "Customers could check where their order is after dispatch.",
    extra: 300000,
    days: 3,
  },
  {
    group: "Checkout",
    question: "Offer gift wrapping?",
    reason: "Shoppers could choose wrapping and write a gift note at checkout.",
    extra: 100000,
    days: 1,
  },
  {
    group: "Storefront",
    question: "Add a wishlist?",
    reason:
      "Customers could save favourite outfits and come back to them later.",
    extra: 200000,
    days: 2,
  },
];
const rupees = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  maximumFractionDigits: 0,
});
const price = (minor: number) => rupees.format(minor / 100);

export default function SwipeExample() {
  const [answers, set] = useState<string[]>([]);
  const card = options[answers.length];
  const total = answers.reduce(
    (sum, answer, i) => sum + (answer === "Include" ? options[i].extra : 0),
    1800000,
  );
  const budget = 2000000;
  return (
    <main className="portal">
      <Brand />
      <small>Practice review</small>
      <section className="review">
        <h1>Clothing shop</h1>
        <p>Try three example decisions. Nothing is saved or sent.</p>
        <div className="row">
          <small role="status">
            {answers.length} of {options.length} answered
          </small>
          <button
            disabled={!answers.length}
            onClick={() => set((a) => a.slice(0, -1))}
          >
            <Undo2 />
            Undo
          </button>
        </div>
        <div className="deckProgress" aria-hidden>
          {options.map((o, i) => (
            <i
              key={o.group}
              data-state={
                i < answers.length
                  ? "answered"
                  : i === answers.length
                    ? "current"
                    : "next"
              }
            />
          ))}
        </div>
        {card ? (
          <SwipeCard
            key={card.group}
            binary
            busy={false}
            group={card.group}
            number={answers.length + 1}
            remaining={options.length - answers.length - 1}
            decide={async (value) => {
              set((prev) => [...prev, value]);
              return true;
            }}
          >
            <h2 aria-live="polite">{card.question}</h2>
            <p>{card.reason}</p>
            <div className="impact">
              <small>
                Additional {price(card.extra)} · {card.days}{" "}
                {card.days === 1 ? "person-day" : "person-days"}
              </small>
              <div className="price">
                {price(total)} → {price(total + card.extra)}
              </div>
              <p className={total + card.extra > budget ? "amber" : ""}>
                {total + card.extra > budget
                  ? price(total + card.extra - budget) +
                    " over the example budget."
                  : "Within the " + price(budget) + " example budget."}
              </p>
            </div>
          </SwipeCard>
        ) : (
          <>
            <h2>Your example brief</h2>
            {options.map((option, i) => (
              <div className="questionRow row" key={option.group}>
                <span>{option.question}</span>
                <strong>{answers[i]}</strong>
              </div>
            ))}
            <div className="impact">
              <small>Example estimate</small>
              <div className="price">{price(total)}</div>
              <p>Budget · {price(budget)}</p>
            </div>
            <button className="primary wide" onClick={() => set([])}>
              Try again
            </button>
          </>
        )}
        <small>
          Drag the centre grip up to discuss or down to decide later.
        </small>
      </section>
    </main>
  );
}
