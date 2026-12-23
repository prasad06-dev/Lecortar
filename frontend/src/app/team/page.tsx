import { OrganizationTeam } from "@/components/auth/organization-team";
import { WorkspaceGate } from "@/components/auth/workspace-gate";

export default function TeamPage() {
  return <WorkspaceGate><OrganizationTeam /></WorkspaceGate>;
}
