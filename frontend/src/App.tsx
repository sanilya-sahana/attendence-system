import { Route, Routes, useLocation } from "react-router-dom";
import { Guard } from "./components/Guard";
import { Message } from "./components/Message";
import { TopBar } from "./components/TopBar";
import { MESSAGES } from "./messages";
import { Home } from "./pages/Home";
import { AddAttendee } from "./pages/AddAttendee";
import { AdminPeople } from "./pages/AdminPeople";
import { CheckIn } from "./pages/CheckIn";
import { ExpectedList } from "./pages/ExpectedList";
import { MyAttendance } from "./pages/MyAttendance";
import { QrScreen } from "./pages/QrScreen";
import { SessionDetail } from "./pages/SessionDetail";
import { SessionForm } from "./pages/SessionForm";
import { Sessions } from "./pages/Sessions";
import { SignInRoute } from "./pages/SignIn";

function NotFound() {
  return (
    <main className="wrap wrap-narrow">
      <Message tone="bad" heading={MESSAGES.not_found.heading}><p>{MESSAGES.not_found.text}</p></Message>
    </main>
  );
}

export function App() {
  // The QR screen is for projection, so it has no top bar (mockup A, spec 4.2); its back link leads out.
  const qrScreen = /^\/sessions\/[^/]+\/qr\/?$/.test(useLocation().pathname);
  return (
    <>
      {!qrScreen && <TopBar />}
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/sign-in" element={<SignInRoute />} />
        <Route path="/check-in" element={<CheckIn />} />
        <Route path="/my-attendance" element={<Guard><MyAttendance /></Guard>} />
        <Route path="/sessions" element={<Guard role="organiser"><Sessions /></Guard>} />
        <Route path="/sessions/new" element={<Guard role="organiser"><SessionForm /></Guard>} />
        <Route path="/sessions/:id" element={<Guard><SessionDetail /></Guard>} />
        <Route path="/sessions/:id/edit" element={<Guard><SessionForm /></Guard>} />
        <Route path="/sessions/:id/add" element={<Guard><AddAttendee /></Guard>} />
        <Route path="/sessions/:id/expected" element={<Guard><ExpectedList /></Guard>} />
        <Route path="/sessions/:id/qr" element={<Guard><QrScreen /></Guard>} />
        <Route path="/admin/people" element={<Guard role="admin"><AdminPeople /></Guard>} />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </>
  );
}
