/**
 * @fileoverview The root component: page navigation, language, and the
 * panels that open over the chat.
 */

import {useEffect, useRef, useState} from 'react';

import CarDetailsPanel from './components/CarDetailsPanel.jsx';
import ComparePanel from './components/ComparePanel.jsx';
import Footer from './components/Footer.jsx';
import Header from './components/Header.jsx';
import useChatSession from './hooks/useChatSession.js';
import ChatPage from './pages/ChatPage.jsx';
import HomePage from './pages/HomePage.jsx';

/**
 * @return {!JSX.Element}
 */
export default function App() {
  const [page, setPage] = useState('home');
  const [language, setLanguage] = useState('en');
  const [draft, setDraft] = useState('');
  const [panel, setPanel] = useState(null);
  const [selectedCars, setSelectedCars] = useState([]);
  const inputRef = useRef(null);
  const endRef = useRef(null);
  const ar = language === 'ar';

  const chat = useChatSession({
    language,
    inputRef,
    onLanguageDetected: setLanguage,
    onReset: () => {
      setSelectedCars([]);
      setPanel(null);
      setPage('chat');
    },
  });

  useEffect(() => {
    document.documentElement.lang = ar ? 'ar' : 'en';
    document.documentElement.dir = ar ? 'rtl' : 'ltr';
  }, [ar]);

  useEffect(() => {
    endRef.current?.scrollIntoView({behavior: 'smooth', block: 'end'});
  }, [chat.messages, chat.busy]);

  useEffect(() => {
    const closeOnEscape = (event) => {
      if (event.key === 'Escape') {
        setPanel(null);
      }
    };
    window.addEventListener('keydown', closeOnEscape);
    return () => window.removeEventListener('keydown', closeOnEscape);
  }, []);

  /** Sends the given text, or the text in the message box. */
  const handleSend = (text = draft) => {
    if (chat.send(text)) {
      setDraft('');
    }
  };

  /** Adds or removes a car from the comparison; at most two are kept. */
  const toggleCompare = (car) =>
    setSelectedCars((old) => {
      if (old.some((item) => item.car_id === car.car_id)) {
        return old.filter((item) => item.car_id !== car.car_id);
      }
      return old.length < 2 ? [...old, car] : [old[1], car];
    });

  return (
    <div className={ar ? 'app arabic' : 'app'} dir={ar ? 'rtl' : 'ltr'}>
      <Header
        page={page}
        ar={ar}
        onNavigate={setPage}
        onToggleLanguage={() => setLanguage(ar ? 'en' : 'ar')}
        onNewChat={chat.startNewChat}
      />
      {page === 'home' ? (
        <HomePage
          ar={ar}
          onStart={() => {
            setPage('chat');
            window.scrollTo({top: 0, behavior: 'smooth'});
          }}
        />
      ) : (
        <ChatPage
          ar={ar}
          messages={chat.messages}
          busy={chat.busy}
          apiError={chat.apiError}
          draft={draft}
          onDraftChange={setDraft}
          onSend={handleSend}
          inputRef={inputRef}
          endRef={endRef}
          selectedCars={selectedCars}
          onShowDetails={(car) => setPanel({type: 'details', car})}
          onToggleCompare={toggleCompare}
          onClearCompare={() => setSelectedCars([])}
          onOpenCompare={() => setPanel({type: 'compare', cars: selectedCars})}
        />
      )}
      <Footer ar={ar} onNavigate={setPage} />
      {panel?.type === 'details' && (
        <CarDetailsPanel
          car={panel.car}
          ar={ar}
          onClose={() => setPanel(null)}
          onCompare={(car) => {
            toggleCompare(car);
            setPanel(null);
          }}
        />
      )}
      {panel?.type === 'compare' && (
        <ComparePanel
          cars={panel.cars}
          ar={ar}
          onClose={() => setPanel(null)}
        />
      )}
    </div>
  );
}
