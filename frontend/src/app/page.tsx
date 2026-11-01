import StaticContent from "@/components/StaticContent";

export default function Home() {

  return (
    <div>
      <header>
        <StaticContent
          slug="home"
          default="# Welcome to the Knowledge Hub"
        />
      </header>
    </div>
  );
}