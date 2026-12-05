export const Th = ({ children }) => <th className="text-left font-semibold px-3 py-2 border-b border-line whitespace-nowrap">{children}</th>;
export const Td = ({ children, className = "" }) => <td className={`px-3 py-2 border-b border-line align-top ${className}`}>{children}</td>;
export const Table = ({ head, children }) => (
  <div className="overflow-x-auto bg-white border border-line rounded-lg">
    <table className="w-full text-sm"><thead><tr>{head.map((h) => <Th key={h}>{h}</Th>)}</tr></thead><tbody>{children}</tbody></table>
  </div>
);
export const PageTitle = ({ children }) => <h1 className="text-2xl font-semibold mb-4">{children}</h1>;
