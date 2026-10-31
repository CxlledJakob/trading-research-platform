import { setThemeChoice, useTheme, type ThemeChoice } from "./theme";

const CHOICES: { value: ThemeChoice; label: string }[] = [
  { value: "system", label: "System" },
  { value: "light", label: "Hell" },
  { value: "dark", label: "Dunkel" },
];

export function ThemeToggle() {
  const { choice } = useTheme();
  return (
    <div className="ui-segmented" role="group" aria-label="Darstellung">
      {CHOICES.map((item) => (
        <button
          key={item.value}
          type="button"
          aria-pressed={choice === item.value}
          onClick={() => setThemeChoice(item.value)}
        >
          {item.label}
        </button>
      ))}
    </div>
  );
}
