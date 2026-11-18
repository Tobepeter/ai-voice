import type { Run } from '@/data/stt'

// 识别结果和参考的逐字差异：删掉的是漏了或听错的原文，加上的是多出来或写错的
export function DiffText(props: { runs: Run[]; text?: string }) {
  if (!props.runs.length) return <span className={props.text ? 'text-destructive' : 'text-muted-foreground'}>{props.text || '（空）'}</span>

  return (
    <span>
      {props.runs.map(([reference, output, errors], index) =>
        errors ? (
          <span key={index}>
            {reference ? <del className='diff'>{reference}</del> : null}
            {output ? <ins className='diff'>{output}</ins> : null}
          </span>
        ) : (
          <span key={index}>{reference}</span>
        )
      )}
    </span>
  )
}
