import Link from "next/link";
import { useState } from "react";
import { Copy, Check, X } from "lucide-react";
import * as Dialog from "@radix-ui/react-dialog";
export function Brand() {
  return (
    <Link href="/" className="brand">
      <span />
      BriefReady
    </Link>
  );
}
export function Modal({
  title,
  close,
  children,
}: {
  title: string;
  close: () => void;
  children: React.ReactNode;
}) {
  return (
    <Dialog.Root open onOpenChange={close}>
      <Dialog.Portal>
        <Dialog.Overlay className="overlay" />
        <Dialog.Content aria-describedby={undefined} className="modal paper">
          <div className="row">
            <Dialog.Title>{title}</Dialog.Title>
            <Dialog.Close aria-label="Close">
              <X />
            </Dialog.Close>
          </div>
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
export function CopyButton({
  value,
  label = "Copy",
}: {
  value: string;
  label?: string;
}) {
  const [state, set] = useState(0);
  return (
    <>
      <button
        type="button"
        disabled={!value}
        onClick={async () => {
          try {
            await navigator.clipboard.writeText(value);
            set(1);
            setTimeout(() => set(0), 1800);
          } catch {
            set(2);
          }
        }}
      >
        {state === 1 ? <Check /> : <Copy />}
        {state === 1 ? "Copied" : label}
      </button>
      {state === 2 && (
        <Modal title="Copy manually" close={() => set(0)}>
          <textarea
            aria-label="Text to copy"
            autoFocus
            onFocus={(e) => e.target.select()}
            readOnly
            value={value}
          />
        </Modal>
      )}
    </>
  );
}
