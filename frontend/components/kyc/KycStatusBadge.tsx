import { BadgeCheck, Clock, ShieldAlert, ShieldQuestion } from "lucide-react";

import { Badge } from "@/components/ui/Badge";
import type { KycStatus } from "@/lib/types";

const map = {
  APPROVED: { tone: "success", label: "KYC verified", Icon: BadgeCheck },
  PENDING: { tone: "warning", label: "KYC under review", Icon: Clock },
  REJECTED: { tone: "danger", label: "KYC rejected", Icon: ShieldAlert },
  NOT_SUBMITTED: { tone: "neutral", label: "KYC not done", Icon: ShieldQuestion },
} as const;

export function KycStatusBadge({ status }: { status: KycStatus }) {
  const { tone, label, Icon } = map[status];
  return (
    <Badge tone={tone}>
      <Icon className="h-3.5 w-3.5" /> {label}
    </Badge>
  );
}
