import { useEffect, useState } from "react";
import { fetchTowns } from "./api.js";

const TYPING_PAUSE = 150; // milliseconds

// A text box that suggests US towns while the user types.
export default function TownInput({ name, label, defaultValue }) {
  const [text, setText] = useState(defaultValue);
  const [typed, setTyped] = useState(""); // empty when we should not suggest
  const [towns, setTowns] = useState([]);
  const [active, setActive] = useState(-1); // picked with the arrow keys

  // Wait for a short pause in the typing, then ask for towns.
  useEffect(() => {
    if (!typed) return;
    let outdated = false;
    const timer = setTimeout(async () => {
      const found = await fetchTowns(typed);
      if (!outdated) {
        setTowns(found);
        setActive(-1);
      }
    }, TYPING_PAUSE);

    return () => {
      outdated = true;
      clearTimeout(timer);
    };
  }, [typed]);

  function handleChange(event) {
    setText(event.target.value);
    setTyped(event.target.value);
    if (!event.target.value) close();
  }

  function close() {
    setTyped("");
    setTowns([]);
    setActive(-1);
  }

  function choose(town) {
    setText(town);
    close();
  }

  function handleKeyDown(event) {
    if (towns.length === 0) return;

    if (event.key === "ArrowDown") {
      event.preventDefault();
      setActive((active + 1) % towns.length);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActive(active <= 0 ? towns.length - 1 : active - 1);
    } else if (event.key === "Enter" && active >= 0) {
      event.preventDefault();
      choose(towns[active]);
    } else if (event.key === "Escape") {
      close();
    }
  }

  const listId = `${name}-towns`;
  return (
    <div className="town-input">
      <label htmlFor={name}>{label}</label>
      <input
        id={name}
        name={name}
        value={text}
        required
        autoComplete="off"
        role="combobox"
        aria-autocomplete="list"
        aria-expanded={towns.length > 0}
        aria-controls={listId}
        aria-activedescendant={active >= 0 ? `${listId}-${active}` : undefined}
        onChange={handleChange}
        onKeyDown={handleKeyDown}
        onFocus={(event) => event.target.select()}
        onBlur={close}
      />
      {/* Keep the cursor in the box while a suggestion is clicked. */}
      <ul
        id={listId}
        role="listbox"
        aria-label={`${label} towns`}
        onMouseDown={(event) => event.preventDefault()}
      >
        {towns.map((town, index) => (
          <li
            key={town}
            id={`${listId}-${index}`}
            role="option"
            aria-selected={index === active}
            onClick={() => choose(town)}
          >
            {town}
          </li>
        ))}
      </ul>
    </div>
  );
}
