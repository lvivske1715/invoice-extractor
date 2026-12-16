import DocumentPage from "./pages/DocumentPage";
import DocumentsPage from "./pages/DocumentsPage";
import ReviewItemPage from "./pages/ReviewItemPage";
import ReviewQueuePage from "./pages/ReviewQueuePage";
import { useRoute, type Route } from "./router";

function Page({ route }: { route: Route }) {
  switch (route.page) {
    case "documents":
      return <DocumentsPage />;
    case "document":
      return <DocumentPage key={route.id} id={route.id} />;
    case "review":
      return <ReviewQueuePage />;
    case "reviewItem":
      return <ReviewItemPage key={route.id} id={route.id} />;
  }
}

export default function App() {
  const route = useRoute();
  const inReview = route.page === "review" || route.page === "reviewItem";
  return (
    <>
      <header className="header">
        <strong>Invoice Extractor</strong>
        <nav>
          <a href="#/documents" className={inReview ? "" : "active"}>
            Documents
          </a>
          <a href="#/review" className={inReview ? "active" : ""}>
            Review queue
          </a>
        </nav>
      </header>
      <main className="main">
        <Page route={route} />
      </main>
    </>
  );
}
