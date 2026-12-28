// The small square with the icon of a step. Its name shows on hover and is read aloud.
import Image from "next/image";
import type { StepKind } from "./stepKinds";

export function KindIcon({
  kind,
  failed = false,
}: {
  kind: StepKind;
  failed?: boolean;
}) {
  return (
    <span
      title={kind.name}
      className={`relative grid size-6.5 shrink-0 place-items-center rounded-lg border bg-white ${failed ? "border-red-700 text-red-700" : "border-neutral-300 text-neutral-600"}`}
    >
      {kind.logo ? (
        <Image src={kind.logo} alt="" width={14} height={14} unoptimized />
      ) : (
        "Icon" in kind && <kind.Icon className="size-3.5" aria-hidden="true" />
      )}
      <span className="sr-only">{kind.name}</span>
    </span>
  );
}
