import Workspace from "../../features/Workspace";
export default async function Page({
  params,
}: {
  params: Promise<{ path?: string[] }>;
}) {
  return <Workspace key={(await params).path?.join("/") || "home"} />;
}
