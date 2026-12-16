import Link from "next/link";
export default function Credits() {
  return (
    <main className="mx-auto grid max-w-xl gap-6 p-8">
      <Link href="/">← Kavach Pay</Link>
      <h1>Photo credits</h1>
      <p>
        <a className="underline" href="https://commons.wikimedia.org/wiki/File:Kathmandu_Durbar_Square_-_2026.jpg">
          Kathmandu Durbar Square
        </a>{" "}
        by Jeena Maharjan,{" "}
        <a className="underline" href="https://creativecommons.org/licenses/by-sa/4.0/">
          CC BY-SA 4.0
        </a>
        . Cropped to fit the layout.
      </p>
      <p>
        <a
          className="underline"
          href="https://commons.wikimedia.org/wiki/File:Beautifully_carved_peacock_window_at_Gorkha_Museum.jpg"
        >
          Peacock window at Gorkha Museum
        </a>{" "}
        by Shadow Ayush,{" "}
        <a className="underline" href="https://creativecommons.org/licenses/by-sa/4.0/">
          CC BY-SA 4.0
        </a>
        . Cropped to fit the layout.
      </p>
    </main>
  );
}
