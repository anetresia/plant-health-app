import { useEffect, useRef, useState } from "react";
import { Icon } from "./Design";
import { getCommunityImage } from "../services/api";

export default function CommunityPhoto({ id, name, available }) {
  const frame = useRef(null);
  const [photo, setPhoto] = useState("");
  useEffect(() => {
    if (!available) return;
    const controller = new AbortController();
    let url;
    const observer = new IntersectionObserver((entries) => {
      if (!entries.some((entry) => entry.isIntersecting)) return;
      observer.disconnect();
      getCommunityImage(id, controller.signal).then((blob) => {
        if (!controller.signal.aborted) {
          url = URL.createObjectURL(blob);
          setPhoto(url);
        }
      }).catch(() => {});
    }, { rootMargin: "100px" });
    observer.observe(frame.current);
    return () => {
      observer.disconnect();
      controller.abort();
      if (url) URL.revokeObjectURL(url);
    };
  }, [id, available]);

  return <div className="community-photo" ref={frame}>
    {available && photo ? <img src={photo} alt={`Shared photo of ${name}`} /> : <Icon name="leaf" size={30} />}
  </div>;
}
