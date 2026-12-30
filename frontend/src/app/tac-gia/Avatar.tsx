/** Ảnh tác giả; chưa có ảnh thì hiện chữ cái đầu của tên gọi. */
export default function Avatar({ name, photo, large }: { name: string; photo?: string | null; large?: boolean }) {
  return (
    <span className={`au-ava${large ? ' lg' : ''}`} aria-hidden={photo && large ? undefined : true}>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      {photo ? <img src={photo} alt={large ? `Ảnh ${name}` : ''} loading={large ? undefined : 'lazy'} /> : name.trim().split(/\s+/).pop()?.[0]?.toUpperCase()}
    </span>
  );
}
