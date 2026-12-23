import { ExternalLink, FileWarning } from "lucide-react";
import { useFile } from "../api";
import { Skeleton } from "./ui";

/**
 * Shows an original paper. The file is fetched with the login and shown from memory,
 * because a plain address in src or href could not carry the app's token.
 */
export function SecureFile({ path, mime, title }: { path: string; mime: string; title: string }) {
  const isText = mime.startsWith("text/");
  const { file, error } = useFile(path, isText);
  if (error) return <div className="file-fallback" role="alert"><FileWarning aria-hidden /><p>The original could not be shown. {error}</p></div>;
  if (!file) return <Skeleton block />;
  return (
    <figure className="file">
      {mime.startsWith("image/") ? <img src={file.url} alt={`Original: ${title}`} />
        : isText ? <pre tabIndex={0} aria-label={`Original: ${title}`}>{file.text}</pre>
        : (
          <object data={file.url} type={mime} aria-label={`Original: ${title}`}>
            <div className="file-fallback"><FileWarning aria-hidden /><p>This device cannot show the file here. Open it full size instead.</p></div>
          </object>
        )}
      <figcaption><a href={file.url} target="_blank" rel="noreferrer"><ExternalLink aria-hidden />Open full size</a></figcaption>
    </figure>
  );
}
